from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.user import ID_TYPE
from app.utils.time import utc_now


class SystemSetting(Base):
    __tablename__ = "system_setting"
    __table_args__ = {"comment": "系统运行参数表"}

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True, comment="配置ID")
    config_key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        comment="配置键",
    )
    config_value: Mapped[Any] = mapped_column(JSON, nullable=False, comment="配置值")
    description: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="配置说明",
    )
    updated_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
        comment="最后更新人ID",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        nullable=False,
        comment="创建时间",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )

