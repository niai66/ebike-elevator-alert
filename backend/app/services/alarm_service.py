from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.alarm import AlarmHandleRecord, AlarmRecord
from app.models.user import User
from app.schemas.alarm import AlarmStatusUpdate
from app.utils.time import utc_now


def get_alarm(db: Session, alarm_id: int) -> AlarmRecord:
    alarm = db.get(AlarmRecord, alarm_id)
    if alarm is None:
        raise AppError("告警记录不存在", status_code=404)
    return alarm


def list_alarms(
    db: Session,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    source_id: int | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> tuple[list[AlarmRecord], int]:
    conditions = []
    if status:
        conditions.append(AlarmRecord.status == status)
    if source_id is not None:
        conditions.append(AlarmRecord.source_id == source_id)
    if start_time is not None:
        conditions.append(AlarmRecord.alarm_time >= start_time)
    if end_time is not None:
        conditions.append(AlarmRecord.alarm_time <= end_time)

    query = select(AlarmRecord)
    count_query = select(func.count()).select_from(AlarmRecord)
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(
        db.scalars(
            query.order_by(AlarmRecord.alarm_time.desc(), AlarmRecord.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def get_alarm_handle_records(
    db: Session,
    alarm_id: int,
) -> list[AlarmHandleRecord]:
    return list(
        db.scalars(
            select(AlarmHandleRecord)
            .where(AlarmHandleRecord.alarm_id == alarm_id)
            .order_by(AlarmHandleRecord.handle_time.asc())
        )
    )


def update_alarm_status(
    db: Session,
    alarm_id: int,
    payload: AlarmStatusUpdate,
    *,
    user: User,
) -> AlarmRecord:
    alarm = get_alarm(db, alarm_id)
    if alarm.status == payload.status:
        return alarm

    old_status = alarm.status
    alarm.status = payload.status
    db.add(
        AlarmHandleRecord(
            alarm_id=alarm.id,
            user_id=user.id,
            old_status=old_status,
            new_status=payload.status,
            handle_remark=payload.remark,
            handle_time=utc_now(),
        )
    )
    db.commit()
    db.refresh(alarm)
    return alarm

