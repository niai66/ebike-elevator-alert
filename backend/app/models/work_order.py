from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE


class WorkOrder(TimestampMixin, Base):
    __tablename__ = "work_order"
    __table_args__ = (
        Index("ix_work_order_alarm_id", "alarm_id"),
        Index("ix_work_order_status", "status"),
        Index("ix_work_order_priority", "priority"),
        Index("ix_work_order_assigned_user_id", "assigned_user_id"),
        Index("ix_work_order_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    work_order_no: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )
    alarm_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("alarm_record.id", ondelete="RESTRICT"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="normal",
        server_default=text("'normal'"),
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    assigned_user_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
    )
    due_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
    )
    completed_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
    )
