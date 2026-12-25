from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, JSON, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, synonym

from app.db.base import Base, TimestampMixin
from app.models.user import ID_TYPE
from app.utils.time import utc_now


class AlarmRecord(TimestampMixin, Base):
    __tablename__ = "alarm_record"
    __table_args__ = (
        Index("ix_alarm_record_task_id", "task_id"),
        Index("ix_alarm_record_point_id", "monitoring_point_id"),
        Index("ix_alarm_record_status", "status"),
        Index("ix_alarm_record_validity", "validity"),
        Index("ix_alarm_record_validity_time", "validity", "alarm_time", "id"),
        {"comment": "业务告警记录表"},
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True, comment="告警ID")
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("detection_task.id", ondelete="RESTRICT"), nullable=False, comment="检测任务ID")
    monitoring_point_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("monitoring_point.id", ondelete="RESTRICT"), nullable=False, comment="监控点位ID")
    source_id = synonym("monitoring_point_id")
    entry_event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("entry_event.id", ondelete="RESTRICT"), nullable=False, unique=True, comment="进入事件ID")
    event_id = synonym("entry_event_id")
    event_key: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, comment="事件唯一键")
    point_name_snapshot: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="点位名称快照")
    source_name_snapshot = synonym("point_name_snapshot")
    device_name_snapshot = synonym("point_name_snapshot")
    building_name_snapshot: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="楼栋名称快照")
    elevator_name_snapshot: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="电梯名称快照")
    track_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="轨迹ID")
    alarm_type: Mapped[str] = mapped_column(String(50), nullable=False, default="e_bike_enter_elevator", comment="告警类型")
    class_name: Mapped[str] = mapped_column(String(50), nullable=False, comment="目标类别")
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False, comment="目标检测置信度")
    bbox: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True, comment="目标边界框")
    image_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, comment="告警截图相对路径")
    alarm_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, comment="确认告警时间")
    validity: Mapped[str] = mapped_column(String(20), nullable=False, default="provisional", comment="有效性：provisional暂定，effective生效，revoked撤销")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", server_default=text("'pending'"), comment="处置状态：pending待处理，in_progress处理中，processed已处理，ignored已忽略")
    revoked_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="撤销时间")
