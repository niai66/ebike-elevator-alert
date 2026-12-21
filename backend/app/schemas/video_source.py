from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    model_validator,
)

from app.ai.roi import RoiRegion, RoiValidationError
from app.models.enums import VideoSourceStatus, VideoSourceType
from app.utils.secrets import mask_connection_uri


class VideoSourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    device_id: int | None = None
    source_type: VideoSourceType
    storage_path: str | None = Field(default=None, max_length=500)
    source_uri: str | None = Field(default=None, max_length=500)
    original_filename: str | None = Field(default=None, max_length=255)
    checksum_sha256: str | None = Field(
        default=None,
        min_length=64,
        max_length=64,
    )
    mime_type: str | None = Field(default=None, max_length=100)
    file_size: int | None = Field(default=None, ge=0)
    duration_seconds: float | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    fps: float | None = Field(default=None, gt=0)
    status: VideoSourceStatus = VideoSourceStatus.ACTIVE

    @model_validator(mode="after")
    def validate_source_location(self) -> "VideoSourceCreate":
        if self.source_type == VideoSourceType.RTSP and not self.source_uri:
            raise ValueError("RTSP 视频源必须提供 source_uri")
        if self.source_type == VideoSourceType.FILE and not (
            self.storage_path or self.source_uri
        ):
            raise ValueError("文件视频源必须提供 storage_path 或 source_uri")
        return self


class VideoSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    device_id: int | None = None
    source_type: VideoSourceType | None = None
    storage_path: str | None = Field(default=None, max_length=500)
    source_uri: str | None = Field(default=None, max_length=500)
    original_filename: str | None = Field(default=None, max_length=255)
    checksum_sha256: str | None = Field(
        default=None,
        min_length=64,
        max_length=64,
    )
    mime_type: str | None = Field(default=None, max_length=100)
    file_size: int | None = Field(default=None, ge=0)
    duration_seconds: float | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    fps: float | None = Field(default=None, gt=0)
    status: VideoSourceStatus | None = None


class VideoSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int | None
    name: str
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
    status: str
    roi_config: dict[str, Any] | None
    created_by: int | None
    created_at: datetime
    updated_at: datetime

    @field_serializer("source_uri")
    def serialize_source_uri(self, value: str | None) -> str | None:
        return mask_connection_uri(value)


class RoiUpdate(BaseModel):
    points: list[tuple[float, float]]
    min_overlap: float = Field(default=0.15, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_roi(self) -> "RoiUpdate":
        try:
            RoiRegion.from_iterable(self.points, min_overlap=self.min_overlap)
        except RoiValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self

    def to_region(self) -> RoiRegion:
        return RoiRegion.from_iterable(
            self.points,
            min_overlap=self.min_overlap,
        )

