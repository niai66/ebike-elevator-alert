from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.roi import RoiRegion
from app.core.exceptions import AppError
from app.models.detection_task import DetectionTask
from app.models.enums import VideoSourceType
from app.models.monitoring_point import MonitoringPoint
from app.models.user import User
from app.schemas.video_source import RoiUpdate, VideoSourceCreate, VideoSourceUpdate
from app.services.file_storage import StoredVideo
from app.services.operation_log_service import add_operation_log
from app.utils.secrets import mask_connection_uri


def create_video_source(
    db: Session,
    payload: VideoSourceCreate,
    *,
    created_by: int,
) -> MonitoringPoint:
    values = payload.model_dump(mode="json")
    _normalize_text_fields(values)
    values["point_code"] = values["point_code"] or _generate_point_code()
    _validate_source_values(
        source_type=values["source_type"],
        storage_path=values.get("storage_path"),
        source_uri=values.get("source_uri"),
    )
    if values["source_type"] in {
        VideoSourceType.RTSP.value,
        VideoSourceType.CAMERA.value,
    }:
        # 在线状态必须由后续真实连接探测写入，登记设备时不能伪造。
        values["status"] = "offline"

    source = MonitoringPoint(**values, created_by=created_by)
    db.add(source)
    try:
        db.flush()
        add_operation_log(
            db,
            user_id=created_by,
            entity_type="monitoring_point",
            entity_id=source.id,
            action="created",
            detail=_audit_values(values),
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("监控点位编码已存在", status_code=409) from exc
    db.refresh(source)
    return source


def create_uploaded_video_source(
    db: Session,
    stored: StoredVideo,
    *,
    name: str,
    building_name: str | None = None,
    elevator_name: str | None = None,
    location: str | None = None,
    created_by: int,
) -> MonitoringPoint:
    source = MonitoringPoint(
        point_code=_generate_point_code(),
        name=name,
        building_name=building_name,
        elevator_name=elevator_name,
        location=location,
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
        enabled=False,
        status="offline",
        created_by=created_by,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    add_operation_log(
        db,
        user_id=created_by,
        entity_type="monitoring_point",
        entity_id=source.id,
        action="uploaded",
    )
    db.commit()
    return source


def get_video_source(
    db: Session,
    source_id: int,
    *,
    owner_id: int | None = None,
) -> MonitoringPoint:
    conditions = [MonitoringPoint.id == source_id]
    if owner_id is not None:
        conditions.append(MonitoringPoint.created_by == owner_id)
    source = db.scalar(select(MonitoringPoint).where(*conditions))
    if source is None:
        # 对无权访问的设备返回 404，避免泄露其他用户是否登记了该设备。
        raise AppError("监控点位不存在", status_code=404)
    return source


def list_video_sources(
    db: Session,
    *,
    page: int,
    page_size: int,
    source_type: str | None = None,
    status: str | None = None,
    creator_keyword: str | None = None,
    owner_id: int | None = None,
) -> tuple[list[MonitoringPoint], int]:
    conditions = []
    if owner_id is not None:
        conditions.append(MonitoringPoint.created_by == owner_id)
    if source_type:
        conditions.append(MonitoringPoint.source_type == source_type)
    if status:
        conditions.append(MonitoringPoint.status == status)
    normalized_creator = creator_keyword.strip() if creator_keyword else ""
    if normalized_creator:
        conditions.append(
            MonitoringPoint.creator.has(
                User.username.contains(normalized_creator)
            )
        )

    query = select(MonitoringPoint)
    count_query = select(func.count()).select_from(MonitoringPoint)
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(
        db.scalars(
            query.order_by(MonitoringPoint.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def update_video_source(
    db: Session,
    source_id: int,
    payload: VideoSourceUpdate,
    *,
    updated_by: int | None = None,
    owner_id: int | None = None,
) -> MonitoringPoint:
    source = get_video_source(db, source_id, owner_id=owner_id)
    changes = payload.model_dump(exclude_unset=True, mode="json")
    _normalize_text_fields(changes)
    if any(
        field in changes and changes[field] is None
        for field in ("name", "source_type", "enabled", "status")
    ):
        raise AppError(
            "设备名称、来源类型、启用状态和接入状态不能设置为空",
            status_code=422,
        )
    if "name" in changes and not changes["name"]:
        raise AppError("设备名称不能为空", status_code=422)
    if "source_uri" in changes:
        incoming_uri = changes["source_uri"]
        if incoming_uri and "***:***@" in incoming_uri:
            raise AppError(
                "不能提交脱敏后的连接地址，请重新输入完整 RTSP 地址",
                status_code=422,
            )

    has_active_task = False
    if source.source_type == VideoSourceType.RTSP.value:
        has_active_task = _has_active_task(db, source.id)
        if has_active_task and any(
            field in changes
            for field in ("source_type", "source_uri", "enabled")
        ):
            raise AppError(
                "该摄像头正在实时监控，请先停止监控再修改连接地址或启用状态",
                status_code=409,
            )

    for field, value in changes.items():
        setattr(source, field, value)
    _validate_source_type(source)
    if has_active_task:
        source.status = "online"
    elif source.source_type in {
        VideoSourceType.RTSP.value,
        VideoSourceType.CAMERA.value,
    }:
        source.status = "offline"
        source.last_seen_time = None
    elif "enabled" in changes:
        source.status = "online" if source.enabled else "offline"

    add_operation_log(
        db,
        user_id=updated_by,
        entity_type="monitoring_point",
        entity_id=source.id,
        action="updated",
        detail=_audit_values(changes),
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("监控点位配置冲突", status_code=409) from exc
    db.refresh(source)
    return source


def delete_video_source(
    db: Session,
    source_id: int,
    *,
    deleted_by: int | None = None,
    owner_id: int | None = None,
) -> None:
    source = get_video_source(db, source_id, owner_id=owner_id)
    task_count = int(
        db.scalar(
            select(func.count())
            .select_from(DetectionTask)
            .where(DetectionTask.monitoring_point_id == source_id)
        )
        or 0
    )
    if task_count:
        raise AppError("监控点位存在历史检测任务，不能删除", status_code=409)
    db.delete(source)
    add_operation_log(
        db,
        user_id=deleted_by,
        entity_type="monitoring_point",
        entity_id=source_id,
        action="deleted",
    )
    db.commit()


def get_roi(
    db: Session,
    source_id: int,
    *,
    owner_id: int | None = None,
) -> RoiRegion | None:
    source = get_video_source(db, source_id, owner_id=owner_id)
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
    *,
    updated_by: int | None = None,
) -> MonitoringPoint:
    source = get_video_source(db, source_id)
    source.roi_config = payload.to_region().to_dict()
    db.commit()
    add_operation_log(
        db,
        user_id=updated_by,
        entity_type="monitoring_point",
        entity_id=source.id,
        action="roi_updated",
    )
    db.commit()
    db.refresh(source)
    return source


def _normalize_text_fields(values: dict) -> None:
    for field in (
        "point_code",
        "name",
        "building_name",
        "elevator_name",
        "location",
        "storage_path",
        "source_uri",
    ):
        if field in values and isinstance(values[field], str):
            normalized = values[field].strip()
            values[field] = normalized or None


def _validate_source_type(source: MonitoringPoint) -> None:
    _validate_source_values(
        source_type=source.source_type,
        storage_path=source.storage_path,
        source_uri=source.source_uri,
    )


def _validate_source_values(
    *,
    source_type: str,
    storage_path: str | None,
    source_uri: str | None,
) -> None:
    if source_type == VideoSourceType.RTSP.value:
        if not source_uri:
            raise AppError("RTSP 监控设备必须填写连接地址", status_code=422)
        try:
            parsed = urlsplit(source_uri)
            hostname = parsed.hostname
        except ValueError as exc:
            raise AppError("RTSP 连接地址格式无效", status_code=422) from exc
        if parsed.scheme.lower() not in {"rtsp", "rtsps"} or not hostname:
            raise AppError(
                "RTSP 连接地址需要以 rtsp:// 或 rtsps:// 开头，并包含主机地址",
                status_code=422,
            )
    if source_type == VideoSourceType.FILE.value and not (
        storage_path or source_uri
    ):
        raise AppError(
            "文件视频源必须提供存储路径或 source_uri",
            status_code=422,
        )


def _audit_values(values: dict) -> dict:
    sanitized = dict(values)
    if "source_uri" in sanitized:
        sanitized["source_uri"] = mask_connection_uri(
            sanitized["source_uri"]
        )
    return sanitized


def _has_active_task(db: Session, source_id: int) -> bool:
    return (
        db.scalar(
            select(DetectionTask.id)
            .where(
                DetectionTask.monitoring_point_id == source_id,
                DetectionTask.status.in_(
                    ("pending", "queued", "running", "stopping")
                ),
            )
            .limit(1)
        )
        is not None
    )


def _generate_point_code() -> str:
    return f"PT-{uuid4().hex[:8].upper()}"
