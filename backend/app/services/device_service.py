from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.device import Device
from app.models.video_source import VideoSource
from app.schemas.device import DeviceCreate, DeviceUpdate


def create_device(db: Session, payload: DeviceCreate) -> Device:
    device = Device(**payload.model_dump(mode="json"))
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def get_device(db: Session, device_id: int) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise AppError("设备不存在", status_code=404)
    return device


def list_devices(
    db: Session,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    device_type: str | None = None,
) -> tuple[list[Device], int]:
    conditions = []
    if status:
        conditions.append(Device.status == status)
    if device_type:
        conditions.append(Device.device_type == device_type)

    query = select(Device)
    count_query = select(func.count()).select_from(Device)
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(
        db.scalars(
            query.order_by(Device.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def update_device(
    db: Session,
    device_id: int,
    payload: DeviceUpdate,
) -> Device:
    device = get_device(db, device_id)
    changes = payload.model_dump(
        exclude_unset=True,
        mode="json",
    )
    for required_field in ("name", "device_type", "status"):
        if required_field in changes and changes[required_field] is None:
            raise AppError(
                f"{required_field} 不能设置为空",
                status_code=422,
            )
    for field, value in changes.items():
        setattr(device, field, value)
    db.commit()
    db.refresh(device)
    return device


def delete_device(db: Session, device_id: int) -> None:
    device = get_device(db, device_id)
    source_count = int(
        db.scalar(
            select(func.count())
            .select_from(VideoSource)
            .where(VideoSource.device_id == device_id)
        )
        or 0
    )
    if source_count:
        raise AppError("设备仍关联视频源，不能删除", status_code=409)

    db.delete(device)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("设备存在关联数据，不能删除", status_code=409) from exc

