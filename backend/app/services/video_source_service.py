from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.roi import RoiRegion
from app.core.exceptions import AppError
from app.models.detection_task import DetectionTask
from app.models.device import Device
from app.models.enums import VideoSourceType
from app.models.video_source import VideoSource
from app.schemas.video_source import (
    RoiUpdate,
    VideoSourceCreate,
    VideoSourceUpdate,
)
from app.services.file_storage import StoredVideo


def create_video_source(
    db: Session,
    payload: VideoSourceCreate,
    *,
    created_by: int,
) -> VideoSource:
    if payload.device_id is not None and db.get(Device, payload.device_id) is None:
        raise AppError("关联设备不存在", status_code=404)

    source = VideoSource(
        **payload.model_dump(mode="json"),
        created_by=created_by,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def create_uploaded_video_source(
    db: Session,
    stored: StoredVideo,
    *,
    name: str,
    created_by: int,
) -> VideoSource:
    source = VideoSource(
        name=name,
        source_type=VideoSourceType.FILE.value,
        storage_path=stored.relative_path,
        original_filename=stored.original_filename,
        checksum_sha256=stored.checksum_sha256,
        mime_type=stored.mime_type,
        file_size=stored.file_size,
        duration_seconds=stored.duration_seconds,
        width=stored.width,
        height=stored.height,
        fps=stored.fps,
        status="active",
        created_by=created_by,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def get_video_source(db: Session, source_id: int) -> VideoSource:
    source = db.get(VideoSource, source_id)
    if source is None:
        raise AppError("视频源不存在", status_code=404)
    return source


def list_video_sources(
    db: Session,
    *,
    page: int,
    page_size: int,
    source_type: str | None = None,
    status: str | None = None,
) -> tuple[list[VideoSource], int]:
    conditions = []
    if source_type:
        conditions.append(VideoSource.source_type == source_type)
    if status:
        conditions.append(VideoSource.status == status)

    query = select(VideoSource)
    count_query = select(func.count()).select_from(VideoSource)
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(
        db.scalars(
            query.order_by(VideoSource.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def update_video_source(
    db: Session,
    source_id: int,
    payload: VideoSourceUpdate,
) -> VideoSource:
    source = get_video_source(db, source_id)
    changes = payload.model_dump(exclude_unset=True, mode="json")
    for required_field in ("name", "source_type", "status"):
        if required_field in changes and changes[required_field] is None:
            raise AppError(
                f"{required_field} 不能设置为空",
                status_code=422,
            )
    for field, value in changes.items():
        setattr(source, field, value)

    if source.device_id is not None and db.get(Device, source.device_id) is None:
        raise AppError("关联设备不存在", status_code=404)
    _validate_source_type(source)

    db.commit()
    db.refresh(source)
    return source


def delete_video_source(db: Session, source_id: int) -> None:
    source = get_video_source(db, source_id)
    task_count = int(
        db.scalar(
            select(func.count())
            .select_from(DetectionTask)
            .where(DetectionTask.source_id == source_id)
        )
        or 0
    )
    if task_count:
        raise AppError("视频源存在历史检测任务，不能删除", status_code=409)

    db.delete(source)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("视频源存在关联数据，不能删除", status_code=409) from exc


def get_roi(db: Session, source_id: int) -> RoiRegion | None:
    source = get_video_source(db, source_id)
    if source.roi_config is None:
        return None
    try:
        return RoiRegion.from_dict(source.roi_config)
    except ValueError as exc:
        raise AppError(f"数据库中的 ROI 配置无效: {exc}", status_code=500) from exc


def update_roi(
    db: Session,
    source_id: int,
    payload: RoiUpdate,
) -> VideoSource:
    source = get_video_source(db, source_id)
    source.roi_config = payload.to_region().to_dict()
    db.commit()
    db.refresh(source)
    return source


def _validate_source_type(source: VideoSource) -> None:
    if (
        source.source_type == VideoSourceType.RTSP
        and not source.source_uri
    ):
        raise AppError("RTSP 视频源必须提供 source_uri", status_code=422)
    if (
        source.source_type == VideoSourceType.FILE
        and not (source.storage_path or source.source_uri)
    ):
        raise AppError(
            "文件视频源必须提供存储路径或 source_uri",
            status_code=422,
        )

