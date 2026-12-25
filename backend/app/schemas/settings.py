from pydantic import BaseModel, Field, model_validator


class SystemSettingsData(BaseModel):
    yolo_confidence: float = Field(ge=0.0, le=1.0)
    yolo_iou: float = Field(ge=0.0, le=1.0)
    frame_interval: int = Field(ge=1)
    violation_entry_frames: int = Field(ge=1)
    violation_effective_frames: int = Field(ge=1)
    violation_exit_frames: int = Field(ge=1)
    violation_lost_grace_frames: int = Field(ge=1)
    alarm_confidence_threshold: float = Field(ge=0.0, le=1.0)
    alarm_cooldown_seconds: int = Field(ge=0, le=300)
    websocket_result_interval_ms: int = Field(ge=100)


class SystemSettingsUpdate(BaseModel):
    yolo_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    yolo_iou: float | None = Field(default=None, ge=0.0, le=1.0)
    frame_interval: int | None = Field(default=None, ge=1)
    violation_entry_frames: int | None = Field(default=None, ge=1)
    violation_effective_frames: int | None = Field(default=None, ge=1)
    violation_exit_frames: int | None = Field(default=None, ge=1)
    violation_lost_grace_frames: int | None = Field(default=None, ge=1)
    alarm_confidence_threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
    alarm_cooldown_seconds: int | None = Field(default=None, ge=0, le=300)
    websocket_result_interval_ms: int | None = Field(default=None, ge=100)

    @model_validator(mode="after")
    def require_change(self) -> "SystemSettingsUpdate":
        if not self.model_fields_set:
            raise ValueError("至少需要提供一个设置项")
        return self

