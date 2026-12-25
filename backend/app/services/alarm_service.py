from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.alarm import AlarmRecord
from app.models.enums import WorkOrderStatus
from app.models.monitoring_point import MonitoringPoint
from app.models.operation_log import OperationLog
from app.models.user import User
from app.models.work_order import WorkOrder
from app.schemas.alarm import AlarmStatusUpdate
from app.services.operation_log_service import add_operation_log


def get_alarm(
    db: Session,
    alarm_id: int,
    *,
    owner_id: int | None = None,
) -> AlarmRecord:
    if owner_id is None:
        alarm = db.get(AlarmRecord, alarm_id)
    else:
        assigned_alarm_ids = select(WorkOrder.alarm_id).where(
            WorkOrder.assigned_user_id == owner_id,
            WorkOrder.alarm_id.is_not(None),
        )
        alarm = db.scalar(
            select(AlarmRecord)
            .join(
                MonitoringPoint,
                MonitoringPoint.id == AlarmRecord.monitoring_point_id,
            )
            .where(
                AlarmRecord.id == alarm_id,
                or_(
                    MonitoringPoint.created_by == owner_id,
                    AlarmRecord.id.in_(assigned_alarm_ids),
                ),
            )
        )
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
    validity: str | None = "effective",
    owner_id: int | None = None,
) -> tuple[list[AlarmRecord], int]:
    conditions = []
    if owner_id is not None:
        conditions.append(MonitoringPoint.created_by == owner_id)
    if status:
        conditions.append(AlarmRecord.status == status)
    if source_id is not None:
        conditions.append(AlarmRecord.monitoring_point_id == source_id)
    if validity:
        conditions.append(AlarmRecord.validity == validity)
    if start_time is not None:
        conditions.append(AlarmRecord.alarm_time >= start_time)
    if end_time is not None:
        conditions.append(AlarmRecord.alarm_time <= end_time)
    query = select(AlarmRecord)
    count_query = select(func.count()).select_from(AlarmRecord)
    if owner_id is not None:
        query = query.join(
            MonitoringPoint,
            MonitoringPoint.id == AlarmRecord.monitoring_point_id,
        )
        count_query = count_query.join(
            MonitoringPoint,
            MonitoringPoint.id == AlarmRecord.monitoring_point_id,
        )
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(db.scalars(query.order_by(AlarmRecord.alarm_time.desc(), AlarmRecord.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return items, total


def get_alarm_handle_records(db: Session, alarm_id: int) -> list[OperationLog]:
    return list(db.scalars(select(OperationLog).where(OperationLog.entity_type == "alarm", OperationLog.entity_id == alarm_id).order_by(OperationLog.created_at.asc())))


def get_latest_alarm_handlers(
    db: Session,
    alarm_ids: list[int],
) -> dict[int, tuple[str, datetime]]:
    if not alarm_ids:
        return {}
    rows = db.execute(
        select(
            OperationLog.entity_id,
            User.username,
            OperationLog.created_at,
        )
        .join(User, User.id == OperationLog.user_id)
        .where(
            OperationLog.entity_type == "alarm",
            OperationLog.action == "status_changed",
            OperationLog.entity_id.in_(alarm_ids),
        )
        .order_by(OperationLog.created_at.asc(), OperationLog.id.asc())
    ).all()
    return {
        int(entity_id): (username, created_at)
        for entity_id, username, created_at in rows
    }


def update_alarm_status(
    db: Session,
    alarm_id: int,
    payload: AlarmStatusUpdate,
    *,
    user: User,
    owner_id: int | None = None,
) -> AlarmRecord:
    alarm = get_alarm(db, alarm_id, owner_id=owner_id)
    if alarm.validity != "effective":
        raise AppError("只有有效告警可以人工处理", status_code=409)
    if alarm.status == payload.status:
        return alarm
    work_order_statuses = set(db.scalars(select(WorkOrder.status).where(WorkOrder.alarm_id == alarm.id)))
    if work_order_statuses & {WorkOrderStatus.PENDING.value, WorkOrderStatus.IN_PROGRESS.value}:
        raise AppError("告警仍有关联的待处理或处理中工单，请先完成或取消工单", status_code=409)
    if payload.status == "ignored" and WorkOrderStatus.COMPLETED.value in work_order_statuses:
        raise AppError("告警已有关联的完成工单，不能改为已忽略", status_code=409)
    remark = payload.remark.strip() if payload.remark else None
    if payload.status == "ignored" and not remark:
        raise AppError("忽略告警时必须填写核查说明或误报原因", status_code=422)
    old_status = alarm.status
    alarm.status = payload.status
    add_operation_log(db, user_id=user.id, entity_type="alarm", entity_id=alarm.id, action="status_changed", old_value=old_status, new_value=payload.status, detail={"remark": remark})
    db.commit()
    db.refresh(alarm)
    return alarm
