import hashlib
from dataclasses import dataclass
from pathlib import Path
import uuid

import cv2
from fastapi import UploadFile

from app.core.config import Settings
from app.core.runtime import PROJECT_ROOT


ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
ALLOWED_MIME_TYPES = {
    "video/mp4",
    "video/x-msvideo",
    "video/quicktime",
    "video/x-matroska",
    "video/webm",
    "application/octet-stream",
}


class FileStorageError(RuntimeError):
    """Raised when an uploaded or generated file cannot be stored safely."""


@dataclass(frozen=True, slots=True)
class StoredVideo:
    relative_path: str
    original_filename: str
    mime_type: str
    file_size: int
    checksum_sha256: str
    duration_seconds: float
    width: int
    height: int
    fps: float


class FileStorageService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.video_directory = PROJECT_ROOT / "uploads/videos"
        self.alarm_directory = PROJECT_ROOT / "uploads/alarms"
        self.video_directory.mkdir(parents=True, exist_ok=True)
        self.alarm_directory.mkdir(parents=True, exist_ok=True)
        self.max_upload_bytes = settings.max_upload_size_mb * 1024 * 1024

    async def save_video_upload(self, upload: UploadFile) -> StoredVideo:
        original_filename = Path(upload.filename or "video").name
        suffix = Path(original_filename).suffix.lower()
        if suffix not in ALLOWED_VIDEO_EXTENSIONS:
            raise FileStorageError(
                f"不支持的视频格式: {suffix or '无扩展名'}"
            )
        if upload.content_type and upload.content_type not in ALLOWED_MIME_TYPES:
            raise FileStorageError(
                f"不支持的视频 MIME 类型: {upload.content_type}"
            )

        file_id = uuid.uuid4().hex
        final_path = self.video_directory / f"{file_id}{suffix}"
        temporary_path = self.video_directory / f".{file_id}.part"
        digest = hashlib.sha256()
        total_size = 0

        try:
            with temporary_path.open("wb") as output:
                while True:
                    chunk = await upload.read(1024 * 1024)
                    if not chunk:
                        break
                    total_size += len(chunk)
                    if total_size > self.max_upload_bytes:
                        raise FileStorageError(
                            "视频文件超过上传大小限制 "
                            f"{self.settings.max_upload_size_mb} MB"
                        )
                    digest.update(chunk)
                    output.write(chunk)

            if total_size == 0:
                raise FileStorageError("上传视频为空")

            temporary_path.replace(final_path)
            metadata = self._inspect_video(final_path)
            return StoredVideo(
                relative_path=final_path.relative_to(PROJECT_ROOT).as_posix(),
                original_filename=original_filename,
                mime_type=upload.content_type or "application/octet-stream",
                file_size=total_size,
                checksum_sha256=digest.hexdigest(),
                duration_seconds=metadata["duration_seconds"],
                width=metadata["width"],
                height=metadata["height"],
                fps=metadata["fps"],
            )
        except FileStorageError:
            temporary_path.unlink(missing_ok=True)
            final_path.unlink(missing_ok=True)
            raise
        except Exception as exc:
            temporary_path.unlink(missing_ok=True)
            final_path.unlink(missing_ok=True)
            raise FileStorageError(f"视频处理失败: {exc}") from exc
        finally:
            await upload.close()

    def save_alarm_frame(
        self,
        *,
        task_id: int,
        event_key: str,
        frame,
    ) -> str:
        event_hash = hashlib.sha1(
            event_key.encode("utf-8")
        ).hexdigest()[:12]
        filename = f"task{task_id}_{event_hash}.jpg"
        final_path = self.alarm_directory / filename
        temporary_path = self.alarm_directory / f".{filename}.part"
        success, encoded = cv2.imencode(
            ".jpg",
            frame,
            [cv2.IMWRITE_JPEG_QUALITY, self.settings.alarm_jpeg_quality],
        )
        if not success:
            raise FileStorageError("告警截图 JPEG 编码失败")

        try:
            temporary_path.write_bytes(encoded.tobytes())
            temporary_path.replace(final_path)
        except OSError as exc:
            temporary_path.unlink(missing_ok=True)
            final_path.unlink(missing_ok=True)
            raise FileStorageError(f"告警截图保存失败: {exc}") from exc
        return final_path.relative_to(PROJECT_ROOT).as_posix()

    def read_video_preview(
        self,
        relative_path: str,
        *,
        position_ms: int = 0,
    ) -> bytes:
        video_path = self.resolve_video_path(relative_path)
        capture = cv2.VideoCapture(str(video_path))
        if not capture.isOpened():
            capture.release()
            raise FileStorageError("视频无法打开")
        try:
            if position_ms > 0:
                capture.set(cv2.CAP_PROP_POS_MSEC, float(position_ms))
            success, frame = capture.read()
        finally:
            capture.release()
        if not success or frame is None:
            raise FileStorageError("无法读取视频预览帧")
        encoded_ok, encoded = cv2.imencode(
            ".jpg",
            frame,
            [cv2.IMWRITE_JPEG_QUALITY, 88],
        )
        if not encoded_ok:
            raise FileStorageError("视频预览帧编码失败")
        return encoded.tobytes()

    def resolve_video_path(self, relative_path: str) -> Path:
        if not relative_path:
            raise FileStorageError("视频存储路径为空")
        candidate = (PROJECT_ROOT / relative_path).resolve()
        allowed_root = self.video_directory.resolve()
        if not candidate.is_relative_to(allowed_root):
            raise FileStorageError("视频路径超出允许的上传目录")
        if not candidate.is_file():
            raise FileStorageError(f"视频文件不存在: {relative_path}")
        return candidate

    def resolve_alarm_path(self, relative_path: str) -> Path:
        if not relative_path:
            raise FileStorageError("告警截图路径为空")
        candidate = (PROJECT_ROOT / relative_path).resolve()
        allowed_root = self.alarm_directory.resolve()
        if not candidate.is_relative_to(allowed_root):
            raise FileStorageError("告警截图路径超出允许目录")
        if not candidate.is_file():
            raise FileStorageError("告警截图不存在")
        return candidate

    def delete_relative_file(self, relative_path: str) -> None:
        try:
            path = (PROJECT_ROOT / relative_path).resolve()
        except (OSError, ValueError):
            return
        allowed_roots = {
            self.video_directory.resolve(),
            self.alarm_directory.resolve(),
        }
        if any(path.is_relative_to(root) for root in allowed_roots):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass

    def _inspect_video(self, path: Path) -> dict[str, float | int]:
        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            capture.release()
            raise FileStorageError("视频无法打开或编码格式不受支持")
        try:
            fps = float(capture.get(cv2.CAP_PROP_FPS))
            total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        finally:
            capture.release()

        if width <= 0 or height <= 0 or total_frames <= 0:
            raise FileStorageError("视频分辨率或帧数无效")
        safe_fps = fps if fps > 0 else 25.0
        return {
            "duration_seconds": round(total_frames / safe_fps, 3),
            "width": width,
            "height": height,
            "fps": round(safe_fps, 3),
        }

