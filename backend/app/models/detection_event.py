from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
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


class DetectionEvent(TimestampMixin, Base):
    """One candidate or confirmed elevator-entry episode."""

    __tablename__ = "detection_event"
    __table_args__ = (
        Index("ix_detection_event_task_id", "task_id"),
        Index("ix_detection_event_source_id", "source_id"),
        Index("ix_detection_event_status", "status"),
        Index("ix_detection_event_first_time", "first_video_time_ms"),
        Index(
            "ix_detection_event_task_track",
            "task_id",
            "track_id",
        ),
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
    event_key: Mapped[str] = mapped_column(
        String(150),
        unique=True,
        index=True,
        nullable=False,
    )
    track_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="enter_elevator",
        server_default=text("'enter_elevator'"),
    )
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    bbox: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    direction: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="unknown",
        server_default=text("'unknown'"),
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    first_frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    confirmed_frame_index: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    closed_frame_index: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    first_video_time_ms: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )
    confirmed_video_time_ms: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True,
    )
    closed_video_time_ms: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True,
    )
