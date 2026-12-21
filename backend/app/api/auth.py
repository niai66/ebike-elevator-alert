from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginData, LoginRequest, UserRead
from app.schemas.common import ApiResponse
from app.services.auth_service import authenticate_user, invalidate_user_tokens


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=ApiResponse[LoginData])
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[LoginData]:
    user = authenticate_user(
        db,
        username=payload.username,
        password=payload.password,
    )
    token, expires_in = create_access_token(user, settings)
    return ApiResponse(
        data=LoginData(
            access_token=token,
            expires_in=expires_in,
            user=UserRead.model_validate(user),
        )
    )


@router.get("/me", response_model=ApiResponse[UserRead])
def get_me(
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[UserRead]:
    return ApiResponse(data=UserRead.model_validate(user))


@router.post("/logout", response_model=ApiResponse[None])
def logout(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[None]:
    invalidate_user_tokens(db, user)
    return ApiResponse(message="已退出登录")

