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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE, User
from app.models.alarm import AlarmRecord


class WorkOrder(TimestampMixin, Base):
    __tablename__ = "work_order"
    __table_args__ = (
        Index("ix_work_order_alarm_id", "alarm_id"),
        Index("ix_work_order_status", "status"),
        Index("ix_work_order_priority", "priority"),
        Index("ix_work_order_assignee_status", "assigned_user_id", "status", "id"),
        Index("ix_work_order_created_at", "created_at"),
        {"comment": "物业处置工单表"},
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True, comment="工单ID")
    work_order_no: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="工单编号",
    )
    alarm_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("alarm_record.id", ondelete="RESTRICT"),
        nullable=True,
        comment="关联告警ID",
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False, comment="工单标题")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="派单要求")
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="normal",
        server_default=text("'normal'"),
        comment="优先级：low低，normal普通，high高，urgent紧急",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        comment="工单状态：pending待处理，in_progress处理中，completed已完成，cancelled已取消",
    )
    assigned_user_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
        comment="负责人ID",
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="开始处理时间",
    )
    completion_note: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="处理结果",
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        ForeignKey("sys_user.id", ondelete="RESTRICT"),
        nullable=True,
        comment="创建人及分派人ID",
    )
    due_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="处理期限",
    )
    completed_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="完成时间",
    )
    assigned_user: Mapped[Optional[User]] = relationship(
        foreign_keys=[assigned_user_id],
        lazy="joined",
    )
    creator: Mapped[Optional[User]] = relationship(
        foreign_keys=[created_by],
        lazy="joined",
    )
    alarm_record: Mapped[Optional[AlarmRecord]] = relationship(
        lazy="joined",
    )

    @property
    def assigned_user_name(self) -> str | None:
        return self.assigned_user.username if self.assigned_user else None

    @property
    def assigned_by_name(self) -> str | None:
        return self.creator.username if self.creator else None

    @property
    def assigned_by(self) -> int | None:
        return self.created_by

    @property
    def assigned_at(self) -> datetime | None:
        return self.created_at

    @property
    def creator_name(self) -> str | None:
        return self.creator.username if self.creator else None

    @property
    def alarm_type(self) -> str | None:
        return self.alarm_record.alarm_type if self.alarm_record else None

    @property
    def alarm_class_name(self) -> str | None:
        return self.alarm_record.class_name if self.alarm_record else None

    @property
    def alarm_location(self) -> str | None:
        alarm = self.alarm_record
        if alarm is None:
            return None
        return (
            " · ".join(
                value
                for value in (
                    alarm.building_name_snapshot,
                    alarm.elevator_name_snapshot,
                )
                if value
            )
            or alarm.point_name_snapshot
            or alarm.device_name_snapshot
        )

    @property
    def alarm_time(self) -> datetime | None:
        return self.alarm_record.alarm_time if self.alarm_record else None

    @property
    def alarm_has_image(self) -> bool:
        return bool(self.alarm_record and self.alarm_record.image_path)
