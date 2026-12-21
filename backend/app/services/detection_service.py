from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.detection_record import DetectionRecord
from app.models.detection_task import DetectionTask


def list_detection_tasks(
    db: Session,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    source_id: int | None = None,
) -> tuple[list[DetectionTask], int]:
    conditions = []
    if status:
        conditions.append(DetectionTask.status == status)
    if source_id is not None:
        conditions.append(DetectionTask.source_id == source_id)

    query = select(DetectionTask)
    count_query = select(func.count()).select_from(DetectionTask)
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


def get_detection_task(db: Session, task_id: int) -> DetectionTask:
    task = db.get(DetectionTask, task_id)
    if task is None:
        raise AppError("检测任务不存在", status_code=404)
    return task


def list_detection_records(
    db: Session,
    *,
    task_id: int,
    page: int,
    page_size: int,
    class_name: str | None = None,
    track_id: int | None = None,
) -> tuple[list[DetectionRecord], int]:
    get_detection_task(db, task_id)
    conditions = [DetectionRecord.task_id == task_id]
    if class_name:
        conditions.append(DetectionRecord.class_name == class_name)
    if track_id is not None:
        conditions.append(DetectionRecord.track_id == track_id)

    total = int(
        db.scalar(
            select(func.count())
            .select_from(DetectionRecord)
            .where(*conditions)
        )
        or 0
    )
    items = list(
        db.scalars(
            select(DetectionRecord)
            .where(*conditions)
            .order_by(
                DetectionRecord.frame_index.asc(),
                DetectionRecord.id.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total

