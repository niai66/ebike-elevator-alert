from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.detection_task import DetectionTask
from app.models.monitoring_point import MonitoringPoint


def list_detection_tasks(
    db: Session,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    source_id: int | None = None,
    owner_id: int | None = None,
) -> tuple[list[DetectionTask], int]:
    conditions = []
    if status:
        conditions.append(DetectionTask.status == status)
    if source_id is not None:
        conditions.append(DetectionTask.source_id == source_id)

    query = select(DetectionTask)
    count_query = select(func.count()).select_from(DetectionTask)
    if owner_id is not None:
        query = query.join(
            MonitoringPoint,
            MonitoringPoint.id == DetectionTask.monitoring_point_id,
        )
        count_query = count_query.join(
            MonitoringPoint,
            MonitoringPoint.id == DetectionTask.monitoring_point_id,
        )
        conditions.append(MonitoringPoint.created_by == owner_id)
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)
    total = int(db.scalar(count_query) or 0)
    items = list(
        db.scalars(
            query.order_by(DetectionTask.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def get_detection_task(
    db: Session,
    task_id: int,
    *,
    owner_id: int | None = None,
) -> DetectionTask:
    if owner_id is None:
        task = db.get(DetectionTask, task_id)
    else:
        task = db.scalar(
            select(DetectionTask)
            .join(
                MonitoringPoint,
                MonitoringPoint.id == DetectionTask.monitoring_point_id,
            )
            .where(
                DetectionTask.id == task_id,
                MonitoringPoint.created_by == owner_id,
            )
        )
    if task is None:
        raise AppError("检测任务不存在", status_code=404)
    return task
