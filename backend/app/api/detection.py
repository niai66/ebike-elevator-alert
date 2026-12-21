from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    PageParams,
    get_current_user,
    get_file_storage,
    get_stream_ticket_store,
    get_task_manager,
    pagination,
    require_admin,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import DetectionTaskStatus
from app.models.user import User
from app.realtime.tickets import StreamTicketStore
from app.schemas.common import ApiResponse, PageData
from app.schemas.detection import (
    DetectionRecordRead,
    DetectionTaskRead,
    DetectionTaskStatusData,
    StartDetectionRequest,
    StreamTicketData,
)
from app.services import detection_service, task_service
from app.services.file_storage import FileStorageService
from app.worker.task_manager import DetectionTaskManager, TaskCapacityError


router = APIRouter(prefix="/detection", tags=["Detection History"])


@router.post("/start", response_model=ApiResponse[DetectionTaskRead])
def start_detection_task(
    payload: StartDetectionRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
    manager: Annotated[DetectionTaskManager, Depends(get_task_manager)],
    storage: Annotated[FileStorageService, Depends(get_file_storage)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[DetectionTaskRead]:
    task, config = task_service.create_detection_task(
        db,
        payload,
        settings=settings,
        storage=storage,
        created_by=user.id,
    )
    try:
        manager.start_task(task.id, config)
    except TaskCapacityError as exc:
        task_service.mark_task_start_failed(db, task, message=str(exc))
        raise AppError(str(exc), status_code=429) from exc
    return ApiResponse(data=DetectionTaskRead.model_validate(task))


@router.post(
    "/{task_id}/stop",
    response_model=ApiResponse[DetectionTaskStatusData],
)
def stop_detection_task(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
    manager: Annotated[DetectionTaskManager, Depends(get_task_manager)],
) -> ApiResponse[DetectionTaskStatusData]:
    task = detection_service.get_detection_task(db, task_id)
    if task.status not in {"pending", "queued", "running"}:
        raise AppError("当前任务状态不可停止", status_code=409)
    if not manager.stop_task(task_id):
        raise AppError("任务不在当前服务进程中运行", status_code=409)
    db.rollback()
    data = task_service.get_task_status_data(
        db,
        task_id,
        active=manager.is_active(task_id),
    )
    return ApiResponse(message="停止请求已提交", data=DetectionTaskStatusData(**data))


@router.get(
    "/{task_id}/status",
    response_model=ApiResponse[DetectionTaskStatusData],
)
def get_task_status(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    manager: Annotated[DetectionTaskManager, Depends(get_task_manager)],
) -> ApiResponse[DetectionTaskStatusData]:
    data = task_service.get_task_status_data(
        db,
        task_id,
        active=manager.is_active(task_id),
    )
    return ApiResponse(data=DetectionTaskStatusData(**data))


@router.post(
    "/{task_id}/stream-ticket",
    response_model=ApiResponse[StreamTicketData],
)
def create_stream_ticket(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    manager: Annotated[DetectionTaskManager, Depends(get_task_manager)],
    ticket_store: Annotated[
        StreamTicketStore,
        Depends(get_stream_ticket_store),
    ],
) -> ApiResponse[StreamTicketData]:
    detection_service.get_detection_task(db, task_id)
    if not manager.is_active(task_id):
        raise AppError("检测任务当前未运行", status_code=409)
    ticket, expires_in = ticket_store.issue(
        task_id=task_id,
        user_id=user.id,
    )
    return ApiResponse(
        data=StreamTicketData(
            ticket=ticket,
            url=f"/api/video/stream/{task_id}?ticket={ticket}",
            expires_in=expires_in,
        )
    )


@router.get("/tasks", response_model=ApiResponse[PageData[DetectionTaskRead]])
def list_detection_tasks(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page_params: Annotated[PageParams, Depends(pagination)],
    status: DetectionTaskStatus | None = Query(default=None),
    source_id: int | None = Query(default=None, ge=1),
) -> ApiResponse[PageData[DetectionTaskRead]]:
    items, total = detection_service.list_detection_tasks(
        db,
        page=page_params.page,
        page_size=page_params.page_size,
        status=status,
        source_id=source_id,
    )
    return ApiResponse(
        data=PageData[DetectionTaskRead](
            items=[DetectionTaskRead.model_validate(item) for item in items],
            total=total,
            page=page_params.page,
            page_size=page_params.page_size,
        )
    )


@router.get(
    "/tasks/{task_id}",
    response_model=ApiResponse[DetectionTaskRead],
)
def get_detection_task(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[DetectionTaskRead]:
    task = detection_service.get_detection_task(db, task_id)
    return ApiResponse(data=DetectionTaskRead.model_validate(task))


@router.get(
    "/tasks/{task_id}/records",
    response_model=ApiResponse[PageData[DetectionRecordRead]],
)
def list_detection_records(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page_params: Annotated[PageParams, Depends(pagination)],
    class_name: str | None = Query(default=None, max_length=50),
    track_id: int | None = Query(default=None, ge=1),
) -> ApiResponse[PageData[DetectionRecordRead]]:
    items, total = detection_service.list_detection_records(
        db,
        task_id=task_id,
        page=page_params.page,
        page_size=page_params.page_size,
        class_name=class_name,
        track_id=track_id,
    )
    return ApiResponse(
        data=PageData[DetectionRecordRead](
            items=[
                DetectionRecordRead.model_validate(item)
                for item in items
            ],
            total=total,
            page=page_params.page,
            page_size=page_params.page_size,
        )
    )

