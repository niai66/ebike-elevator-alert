from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import PageParams, get_current_user, pagination, require_admin
from app.db.session import get_db
from app.models.enums import DeviceStatus, DeviceType
from app.models.user import User
from app.schemas.common import ApiResponse, PageData
from app.schemas.device import DeviceCreate, DeviceRead, DeviceUpdate
from app.services import device_service


router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post("", response_model=ApiResponse[DeviceRead])
def create_device(
    payload: DeviceCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
) -> ApiResponse[DeviceRead]:
    device = device_service.create_device(db, payload)
    return ApiResponse(data=DeviceRead.model_validate(device))


@router.get("", response_model=ApiResponse[PageData[DeviceRead]])
def list_devices(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page_params: Annotated[PageParams, Depends(pagination)],
    status: DeviceStatus | None = Query(default=None),
    device_type: DeviceType | None = Query(default=None),
) -> ApiResponse[PageData[DeviceRead]]:
    items, total = device_service.list_devices(
        db,
        page=page_params.page,
        page_size=page_params.page_size,
        status=status,
        device_type=device_type,
    )
    return ApiResponse(
        data=PageData[DeviceRead](
            items=[DeviceRead.model_validate(item) for item in items],
            total=total,
            page=page_params.page,
            page_size=page_params.page_size,
        )
    )


@router.get("/{device_id}", response_model=ApiResponse[DeviceRead])
def get_device(
    device_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[DeviceRead]:
    device = device_service.get_device(db, device_id)
    return ApiResponse(data=DeviceRead.model_validate(device))


@router.put("/{device_id}", response_model=ApiResponse[DeviceRead])
def update_device(
    device_id: int,
    payload: DeviceUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
) -> ApiResponse[DeviceRead]:
    device = device_service.update_device(db, device_id, payload)
    return ApiResponse(data=DeviceRead.model_validate(device))


@router.delete("/{device_id}", response_model=ApiResponse[None])
def delete_device(
    device_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
) -> ApiResponse[None]:
    device_service.delete_device(db, device_id)
    return ApiResponse(message="设备已删除")

