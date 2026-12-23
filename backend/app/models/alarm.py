from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE
from app.utils.time import utc_now


class AlarmRecord(TimestampMixin, Base):
    __tablename__ = "alarm_record"
    __table_args__ = (
        Index("ix_alarm_record_task_id", "task_id"),
        Index("ix_alarm_record_source_id", "source_id"),
        Index("ix_alarm_record_alarm_time", "alarm_time"),
        Index("ix_alarm_record_status", "status"),
        Index("ix_alarm_record_event_id", "event_id", unique=True),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("detection_task.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("video_source.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("detection_event.id", ondelete="RESTRICT"),
        nullable=True,
    )
    event_key: Mapped[str] = mapped_column(
        String(150),
        unique=True,
        nullable=False,
    )
    track_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    alarm_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="two_wheeler_enter_elevator",
    )
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    bbox: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    image_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    alarm_time: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_now,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )


class AlarmHandleRecord(Base):
    __tablename__ = "alarm_handle_record"
    __table_args__ = (
        Index("ix_alarm_handle_alarm_id", "alarm_id"),
        Index("ix_alarm_handle_time", "handle_time"),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    alarm_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("alarm_record.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=False,
    )
    old_status: Mapped[str] = mapped_column(String(20), nullable=False)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    handle_remark: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    handle_time: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_now,
    )

