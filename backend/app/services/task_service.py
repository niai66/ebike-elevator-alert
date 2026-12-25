from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.detector import DetectorError, resolve_model_reference
from app.ai.roi import RoiRegion, RoiValidationError
from app.core.config import Settings
from app.core.exceptions import AppError
from app.models.detection_task import DetectionTask
from app.models.video_source import VideoSource
from app.schemas.detection import StartDetectionRequest
from app.services import settings_service
from app.services.file_storage import FileStorageError, FileStorageService
from app.utils.time import china_now, utc_now
from app.worker.config import WorkerRuntimeConfig


def create_detection_task(
    db: Session,
    payload: StartDetectionRequest,
    *,
    settings: Settings,
    storage: FileStorageService,
    created_by: int,
) -> tuple[DetectionTask, WorkerRuntimeConfig]:
    source = db.get(VideoSource, payload.source_id)
    if source is None:
        raise AppError("视频源不存在", status_code=404)
    if source.source_type == "file" and not source.storage_path:
        raise AppError("本地视频源缺少文件路径", status_code=422)
    if source.source_type == "rtsp" and not source.source_uri:
        raise AppError("RTSP 监控设备缺少连接地址", status_code=422)
    if source.source_type not in {"file", "rtsp"}:
        raise AppError("当前不支持该视频源类型", status_code=422)
    if not source.enabled:
        raise AppError("监控点位尚未启用", status_code=422)
    if not source.roi_config:
        raise AppError("请先为视频源配置 ROI", status_code=422)

    active_task = db.scalar(
        select(DetectionTask)
        .where(
            DetectionTask.source_id == source.id,
            DetectionTask.status.in_(("pending", "queued", "running", "stopping")),
        )
        .order_by(DetectionTask.id.desc())
        .limit(1)
    )
    if active_task is not None:
        raise AppError(
            f"该视频源已有活动任务 #{active_task.id}，请等待完成或先停止",
            status_code=409,
        )

    try:
        RoiRegion.from_dict(source.roi_config)
        if source.source_type == "file":
            storage.resolve_video_path(source.storage_path)
        model_path = resolve_model_reference(settings.yolo_model_path)
    except (RoiValidationError, FileStorageError, DetectorError) as exc:
        raise AppError(str(exc), status_code=422) from exc

    system_settings = settings_service.get_system_settings(db)
    target_classes = tuple(
        payload.target_classes or sorted(settings.target_class_names)
    )
    unsupported_classes = set(target_classes) - set(settings.target_class_names)
    if unsupported_classes:
        raise AppError(
            "不支持的目标类别: " + ", ".join(sorted(unsupported_classes)),
            status_code=422,
        )
    config = WorkerRuntimeConfig(
        source_id=source.id,
        model_path=model_path,
        confidence=_coalesce(
            payload.confidence,
            system_settings.yolo_confidence,
        ),
        iou=_coalesce(payload.iou, system_settings.yolo_iou),
        image_size=_coalesce(payload.image_size, settings.yolo_image_size),
        device=settings.yolo_device,
        frame_interval=_coalesce(
            payload.frame_interval,
            system_settings.frame_interval,
        ),
        target_classes=target_classes,
        track_high_threshold=settings.byte_track_high_threshold,
        track_low_threshold=settings.byte_track_low_threshold,
        track_new_threshold=settings.byte_track_new_track_threshold,
        track_buffer=max(settings.byte_track_buffer, 90),
        track_match_threshold=settings.byte_track_match_threshold,
        entry_frames=_coalesce(
            payload.entry_frames,
            system_settings.violation_entry_frames,
        ),
        exit_frames=_coalesce(
            payload.exit_frames,
            system_settings.violation_exit_frames,
        ),
        lost_grace_frames=_coalesce(
            payload.lost_grace_frames,
            system_settings.violation_lost_grace_frames,
        ),
        alarm_cooldown_seconds=system_settings.alarm_cooldown_seconds,
        alarm_confidence_threshold=(
            system_settings.alarm_confidence_threshold
        ),
        db_commit_interval_seconds=settings.worker_commit_interval_seconds,
        websocket_result_interval_ms=(
            system_settings.websocket_result_interval_ms
        ),
        alarm_jpeg_quality=settings.alarm_jpeg_quality,
        detect_initial_inside=(
            payload.detect_initial_inside
            if payload.detect_initial_inside is not None
            else source.source_type == "file"
        ),
        effective_frames=system_settings.violation_effective_frames,
    )
    task_name = (
        payload.task_name.strip()
        if payload.task_name and payload.task_name.strip()
        else f"{source.name} - {china_now():%Y%m%d%H%M%S}"
    )
    task = DetectionTask(
        source_id=source.id,
        task_name=task_name[:100],
        status="queued",
        config_snapshot=config.to_snapshot(),
        progress=0,
        processed_frames=0,
        created_by=created_by,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task, config


def get_task_status_data(
    db: Session,
    task_id: int,
    *,
    active: bool,
) -> dict:
    task = db.get(DetectionTask, task_id)
    if task is None:
        raise AppError("检测任务不存在", status_code=404)
    return {
        "id": task.id,
        "status": task.status,
        "progress": task.progress,
        "processed_frames": task.processed_frames,
        "total_frames": task.total_frames,
        "error_message": task.error_message,
        "active": active,
        "start_time": task.start_time,
        "end_time": task.end_time,
    }


def mark_task_start_failed(
    db: Session,
    task: DetectionTask,
    *,
    message: str,
) -> None:
    task.status = "failed"
    task.error_message = message[:500]
    task.end_time = utc_now()
    db.commit()


def _coalesce(value, fallback):
    return fallback if value is None else value

