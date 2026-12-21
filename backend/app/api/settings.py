from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.settings import SystemSettingsData, SystemSettingsUpdate
from app.services import settings_service


router = APIRouter(prefix="/settings", tags=["System Settings"])


@router.get("", response_model=ApiResponse[SystemSettingsData])
def get_settings(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[SystemSettingsData]:
    return ApiResponse(data=settings_service.get_system_settings(db))


@router.put("", response_model=ApiResponse[SystemSettingsData])
def update_settings(
    payload: SystemSettingsUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
) -> ApiResponse[SystemSettingsData]:
    data = settings_service.update_system_settings(db, payload, user=user)
    return ApiResponse(data=data)

