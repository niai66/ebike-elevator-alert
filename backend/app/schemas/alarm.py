from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AlarmRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    source_id: int
    event_key: str
    track_id: int
    alarm_type: str
    class_name: str
    confidence: float
    bbox: dict[str, Any] | None
    image_path: str | None
    alarm_time: datetime
    status: str
    created_at: datetime
    updated_at: datetime


class AlarmHandleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    alarm_id: int
    user_id: int
    old_status: str
    new_status: str
    handle_remark: str | None
    handle_time: datetime


class AlarmStatusUpdate(BaseModel):
    status: Literal["processed", "ignored"]
    remark: str | None = Field(default=None, max_length=500)


class AlarmDetailData(BaseModel):
    alarm: AlarmRead
    handle_records: list[AlarmHandleRead]

