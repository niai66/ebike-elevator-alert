from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DeviceStatus, DeviceType


class DeviceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    device_type: DeviceType
    status: DeviceStatus = DeviceStatus.OFFLINE
    last_seen_time: datetime | None = None


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    device_type: DeviceType | None = None
    status: DeviceStatus | None = None
    last_seen_time: datetime | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str | None
    device_type: str
    status: str
    last_seen_time: datetime | None
    created_at: datetime
    updated_at: datetime

