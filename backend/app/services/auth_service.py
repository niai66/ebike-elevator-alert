from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import TokenError, decode_access_token, verify_password
from app.models.user import User
from app.utils.time import utc_now


def authenticate_user(
    db: Session,
    *,
    username: str,
    password: str,
) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if (
        user is None
        or user.status != 1
        or not verify_password(password, user.password_hash)
    ):
        raise AppError("用户名或密码错误", status_code=401)

    user.last_login_time = utc_now()
    db.commit()
    db.refresh(user)
    return user


def invalidate_user_tokens(db: Session, user: User) -> None:
    user.token_version += 1
    db.commit()


def get_user_from_token(
    db: Session,
    token: str,
    settings: Settings,
) -> User:
    try:
        payload = decode_access_token(token, settings)
    except TokenError as exc:
        raise AppError(str(exc), status_code=401) from exc

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError("访问令牌用户标识无效", status_code=401) from exc

    user = db.get(User, user_id)
    if user is None or user.status != 1:
        raise AppError("用户不存在或已被禁用", status_code=401)
    if int(payload.get("ver", -1)) != user.token_version:
        raise AppError("登录状态已失效，请重新登录", status_code=401)
    return user

