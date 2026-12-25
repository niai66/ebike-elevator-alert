from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class User(TimestampMixin, Base):
    __tablename__ = "sys_user"
    __table_args__ = {"comment": "系统用户账号表"}

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True, comment="用户ID")
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="登录用户名",
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码哈希")
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="operator",
        server_default=text("'operator'"),
        comment="角色：admin管理员，operator普通用户",
    )
    status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
        comment="账号状态：1启用，0禁用",
    )
    token_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
        comment="登录令牌版本",
    )
    last_login_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="最近登录时间",
    )

