from pathlib import Path

import cv2

from app.video.base import VideoSource, VideoSourceError
from app.video.types import FramePacket, VideoMetadata


class FileVideoSource(VideoSource):
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().resolve()
        self._capture: cv2.VideoCapture | None = None
        self._metadata: VideoMetadata | None = None
        self._frame_index = 0

    def open(self) -> None:
        if not self.path.is_file():
            raise VideoSourceError(f"视频文件不存在: {self.path}")

        capture = cv2.VideoCapture(str(self.path))
        if not capture.isOpened():
            capture.release()
            raise VideoSourceError(f"无法打开视频文件: {self.path}")

        fps = float(capture.get(cv2.CAP_PROP_FPS))
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if width <= 0 or height <= 0:
            capture.release()
            raise VideoSourceError(f"视频分辨率无效: {self.path}")

        safe_fps = fps if fps > 0 else 25.0
        self._capture = capture
        self._frame_index = 0
        self._metadata = VideoMetadata(
            width=width,
            height=height,
            fps=safe_fps,
            total_frames=max(total_frames, 0),
            duration_seconds=(
                total_frames / safe_fps if total_frames > 0 else 0.0
            ),
        )

    def read(self) -> FramePacket | None:
        if self._capture is None or self._metadata is None:
            raise VideoSourceError("视频源尚未打开")

        success, frame = self._capture.read()
        if not success or frame is None:
            return None

        position_ms = float(self._capture.get(cv2.CAP_PROP_POS_MSEC))
        if position_ms <= 0:
            position_ms = (
                self._frame_index * 1000.0 / self._metadata.fps
            )

        packet = FramePacket(
            frame=frame,
            frame_index=self._frame_index,
            video_time_ms=position_ms,
        )
        self._frame_index += 1
        return packet

    def release(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    @property
    def metadata(self) -> VideoMetadata:
        if self._metadata is None:
            raise VideoSourceError("视频源尚未打开")
        return self._metadata

