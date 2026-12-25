from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from app.ai.roi import DoorLineRegion, RoiRegion, RoiValidationError
from app.models.enums import VideoSourceType
from app.utils.secrets import mask_connection_uri


class VideoSourceCreate(BaseModel):
    point_code: str | None = Field(default=None, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    building_name: str | None = Field(default=None, max_length=100)
    elevator_name: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    source_type: VideoSourceType
    storage_path: str | None = Field(default=None, max_length=500)
    source_uri: str | None = Field(default=None, max_length=500)
    enabled: bool = False
    status: Literal["online", "offline"] = "offline"

    @model_validator(mode="after")
    def validate_source_location(self) -> "VideoSourceCreate":
        if self.source_type == VideoSourceType.RTSP and not self.source_uri:
            raise ValueError("RTSP 视频源必须提供 source_uri")
        if self.source_type == VideoSourceType.FILE and not (self.storage_path or self.source_uri):
            raise ValueError("文件视频源必须提供 storage_path 或 source_uri")
        return self


class VideoSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    building_name: str | None = Field(default=None, max_length=100)
    elevator_name: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    source_type: VideoSourceType | None = None
    storage_path: str | None = Field(default=None, max_length=500)
    source_uri: str | None = Field(default=None, max_length=500)
    enabled: bool | None = None
    status: Literal["online", "offline"] | None = None


class VideoSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    point_code: str
    name: str
    building_name: str | None
    elevator_name: str | None
    location: str | None
    source_type: str
    storage_path: str | None
    source_uri: str | None
    original_filename: str | None
    checksum_sha256: str | None
    mime_type: str | None
    file_size: int | None
    duration_seconds: float | None
    width: int | None
    height: int | None
    fps: float | None
    enabled: bool
    status: str
    last_seen_time: datetime | None
    roi_config: dict[str, Any] | None
    created_by: int | None
    creator_name: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_serializer("source_uri")
    def serialize_source_uri(self, value: str | None) -> str | None:
        return mask_connection_uri(value)


class DoorLineUpdate(BaseModel):
    start: tuple[float, float]
    end: tuple[float, float]
    margin: float = Field(default=0.015, ge=0.0, le=0.25)

    def to_region(self) -> DoorLineRegion:
        return DoorLineRegion(start=self.start, end=self.end, margin=self.margin)


class RoiUpdate(BaseModel):
    points: list[tuple[float, float]]
    min_overlap: float = Field(default=0.15, ge=0.0, le=1.0)
    door_line: DoorLineUpdate | None = None

    @model_validator(mode="after")
    def validate_roi(self) -> "RoiUpdate":
        try:
            self.to_region()
        except RoiValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self

    def to_region(self) -> RoiRegion:
        return RoiRegion.from_iterable(
            self.points,
            min_overlap=self.min_overlap,
            door_line=self.door_line.to_region() if self.door_line else None,
        )
