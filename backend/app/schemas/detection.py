from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DetectionTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int
    task_name: str
    status: str
    config_snapshot: dict[str, Any] | None
    progress: int
    processed_frames: int
    total_frames: int | None
    error_message: str | None
    created_by: int | None
    start_time: datetime | None
    end_time: datetime | None
    created_at: datetime
    updated_at: datetime


class DetectionRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    frame_index: int
    video_time_ms: float
    track_id: int | None
    class_name: str
    confidence: float
    bbox: dict[str, Any]
    in_roi: bool
    violation_state: str | None
    created_at: datetime


class StartDetectionRequest(BaseModel):
    source_id: int = Field(ge=1)
    task_name: str | None = Field(default=None, max_length=100)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    iou: float | None = Field(default=None, ge=0.0, le=1.0)
    image_size: int | None = Field(default=None, ge=32, le=2048)
    frame_interval: int | None = Field(default=None, ge=1)
    target_classes: list[str] | None = Field(default=None, min_length=1)
    entry_frames: int | None = Field(default=None, ge=1)
    exit_frames: int | None = Field(default=None, ge=1)
    lost_grace_frames: int | None = Field(default=None, ge=1)
    detection_record_interval: int | None = Field(default=None, ge=1)

    @field_validator("target_classes")
    @classmethod
    def normalize_target_classes(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None
        normalized = list(
            dict.fromkeys(name.strip() for name in value if name.strip())
        )
        if not normalized:
            raise ValueError("target_classes 不能包含空类别")
        return normalized


class DetectionTaskStatusData(BaseModel):
    id: int
    status: str
    progress: int
    processed_frames: int
    total_frames: int | None
    error_message: str | None
    active: bool
    start_time: datetime | None
    end_time: datetime | None


class StreamTicketData(BaseModel):
    ticket: str
    url: str
    expires_in: int

