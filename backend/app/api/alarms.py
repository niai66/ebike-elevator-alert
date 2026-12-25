from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    PageParams,
    get_current_user,
    get_file_storage,
    pagination,
)
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import AlarmStatus
from app.models.entry_event import EntryEvent
from app.models.user import User
from app.schemas.alarm import (
    AlarmDetailData,
    AlarmEntryEventRead,
    AlarmLogRead,
    AlarmRead,
    AlarmStatusUpdate,
)
from app.schemas.common import ApiResponse, PageData
from app.services import alarm_service
from app.services.file_storage import FileStorageError, FileStorageService


router = APIRouter(prefix="/alarms", tags=["Alarms"])


@router.get("", response_model=ApiResponse[PageData[AlarmRead]])
def list_alarms(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page_params: Annotated[PageParams, Depends(pagination)],
    status: AlarmStatus | None = Query(default=None),
    source_id: int | None = Query(default=None, ge=1),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
) -> ApiResponse[PageData[AlarmRead]]:
    items, total = alarm_service.list_alarms(
        db,
        page=page_params.page,
        page_size=page_params.page_size,
        status=status,
        source_id=source_id,
        start_time=start_time,
        end_time=end_time,
        owner_id=None if user.role == "admin" else user.id,
    )
    latest_handlers = alarm_service.get_latest_alarm_handlers(
        db,
        [item.id for item in items],
    )
    return ApiResponse(
        data=PageData[AlarmRead](
            items=[
                AlarmRead.model_validate(item).model_copy(
                    update={
                        "handler_name": latest_handlers.get(item.id, (None, None))[0],
                        "handled_time": latest_handlers.get(item.id, (None, None))[1],
                    }
                )
                for item in items
            ],
            total=total,
            page=page_params.page,
            page_size=page_params.page_size,
        )
    )


@router.get("/{alarm_id}", response_model=ApiResponse[AlarmDetailData])
def get_alarm(
    alarm_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[AlarmDetailData]:
    alarm = alarm_service.get_alarm(
        db,
        alarm_id,
        owner_id=None if user.role == "admin" else user.id,
    )
    handles = alarm_service.get_alarm_handle_records(db, alarm_id)
    user_ids = {item.user_id for item in handles if item.user_id is not None}
    operator_names = (
        dict(
            db.execute(
                select(User.id, User.username).where(User.id.in_(user_ids))
            ).all()
        )
        if user_ids
        else {}
    )
    entry_event = db.get(EntryEvent, alarm.entry_event_id)
    return ApiResponse(
        data=AlarmDetailData(
            alarm=AlarmRead.model_validate(alarm),
            entry_event=(
                AlarmEntryEventRead.model_validate(entry_event)
                if entry_event is not None
                else None
            ),
            handle_records=[
                AlarmLogRead.model_validate(item).model_copy(
                    update={
                        "operator_name": operator_names.get(item.user_id),
                    }
                )
                for item in handles
            ],
        )
    )


@router.put("/{alarm_id}/status", response_model=ApiResponse[AlarmRead])
def update_alarm_status(
    alarm_id: int,
    payload: AlarmStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[AlarmRead]:
    alarm = alarm_service.update_alarm_status(
        db,
        alarm_id,
        payload,
        user=user,
        owner_id=None if user.role == "admin" else user.id,
    )
    return ApiResponse(data=AlarmRead.model_validate(alarm))


@router.get("/{alarm_id}/image")
def get_alarm_image(
    alarm_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    storage: Annotated[FileStorageService, Depends(get_file_storage)],
) -> FileResponse:
    alarm = alarm_service.get_alarm(
        db,
        alarm_id,
        owner_id=None if user.role == "admin" else user.id,
    )
    if not alarm.image_path:
        raise AppError("该告警没有截图", status_code=404)
    try:
        image_path = storage.resolve_alarm_path(alarm.image_path)
    except FileStorageError as exc:
        raise AppError(str(exc), status_code=404) from exc
    return FileResponse(
        image_path,
        media_type="image/jpeg",
        filename=f"alarm-{alarm.id}.jpg",
    )

