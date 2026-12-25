from dataclasses import dataclass
from typing import Annotated, Callable

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.user import User
from app.services.file_storage import FileStorageService
from app.realtime.tickets import StreamTicketStore
from app.realtime.notifications import NotificationEventBus
from app.worker.task_manager import DetectionTaskManager
from app.services.auth_service import get_user_from_token


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def get_file_storage(request: Request) -> FileStorageService:
    return request.app.state.file_storage


def get_task_manager(request: Request) -> DetectionTaskManager:
    return request.app.state.task_manager


def get_stream_ticket_store(request: Request) -> StreamTicketStore:
    return request.app.state.stream_ticket_store


def get_notification_bus(request: Request) -> NotificationEventBus:
    return request.app.state.notification_bus


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("缺少访问令牌", status_code=401)

    return get_user_from_token(db, credentials.credentials, settings)


def require_roles(*roles: str) -> Callable:
    def dependency(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.role not in roles:
            raise AppError("当前用户无权执行此操作", status_code=403)
        return user

    return dependency


def require_admin(
    user: Annotated[User, Depends(require_roles("admin"))],
) -> User:
    return user

