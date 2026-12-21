from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.time import utc_now
from datetime import datetime


class DetectionRecord(Base):
    __tablename__ = "detection_record"
    __table_args__ = (
        Index("ix_detection_record_task_frame", "task_id", "frame_index"),
        Index("ix_detection_record_track_id", "task_id", "track_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    task_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("detection_task.id", ondelete="RESTRICT"),
        nullable=False,
    )
    frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    video_time_ms: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    track_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    class_name: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    bbox: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    in_roi: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    violation_state: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

