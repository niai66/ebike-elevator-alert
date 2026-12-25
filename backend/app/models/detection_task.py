from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, synonym

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE


class DetectionTask(TimestampMixin, Base):
    __tablename__ = "detection_task"
    __table_args__ = (
        Index("ix_detection_task_point_id", "monitoring_point_id"),
        Index("ix_detection_task_status", "status"),
        Index("ix_detection_task_created_at", "created_at"),
        {"comment": "检测任务记录表"},
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True, comment="任务ID")
    monitoring_point_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("monitoring_point.id", ondelete="RESTRICT"),
        nullable=False,
        comment="监控点位ID",
    )
    source_id = synonym("monitoring_point_id")
    task_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="任务名称")
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        comment="任务状态：pending待处理，queued排队中，running运行中，stopping停止中，completed已完成，failed失败，stopped已停止",
    )
    config_snapshot: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="启动时配置快照",
    )
    progress: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
        comment="进度百分比",
    )
    processed_frames: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
        comment="已处理帧数",
    )
    total_frames: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="总帧数")
    error_message: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="失败原因",
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
        comment="创建人ID",
    )
    start_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="开始时间",
    )
    end_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="结束时间",
    )

