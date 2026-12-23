from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE


class Device(TimestampMixin, Base):
    __tablename__ = "device"
    __table_args__ = (
        Index("ix_device_status", "status"),
        Index("ix_device_type", "device_type"),
        Index("ix_device_elevator_id", "elevator_id"),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    elevator_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("elevator.id", ondelete="RESTRICT"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    device_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="offline",
        server_default=text("'offline'"),
    )
    last_seen_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
    )

