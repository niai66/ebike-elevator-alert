from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AlarmRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    monitoring_point_id: int
    source_id: int
    point_name_snapshot: str | None
    device_name_snapshot: str | None
    source_name_snapshot: str | None
    building_name_snapshot: str | None
    elevator_name_snapshot: str | None
    entry_event_id: int
    event_id: int
    event_key: str
    track_id: int
    alarm_type: str
    class_name: str
    confidence: float
    bbox: dict[str, Any] | None
    image_path: str | None
    alarm_time: datetime
    validity: str
    status: str
    handler_name: str | None = None
    handled_time: datetime | None = None
    revoked_time: datetime | None
    created_at: datetime
    updated_at: datetime


class AlarmLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    operator_name: str | None = None
    action: str
    old_value: str | None
    new_value: str | None
    detail: dict[str, Any] | None
    created_at: datetime


class AlarmStatusUpdate(BaseModel):
    status: Literal["processed", "ignored"]
    remark: str | None = Field(default=None, max_length=500)


class AlarmEntryEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    track_ids: list[int]
    first_frame_index: int
    confirmed_frame_index: int | None
    effective_frame_index: int | None
    closed_frame_index: int | None
    first_video_time_ms: float
    confirmed_video_time_ms: float | None
    effective_video_time_ms: float | None
    closed_video_time_ms: float | None


class AlarmDetailData(BaseModel):
    alarm: AlarmRead
    entry_event: AlarmEntryEventRead | None = None
    handle_records: list[AlarmLogRead]
