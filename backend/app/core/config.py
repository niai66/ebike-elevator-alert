from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.ai.class_names import normalize_class_name
from app.core.runtime import PROJECT_ROOT


class Settings(BaseSettings):
    app_name: str = "基于目标检测的电瓶车进入电梯识别与告警系统"
    app_version: str = "0.1.0"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    api_prefix: str = "/api"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    database_url: str = (
        "mysql+pymysql://root:change-me@127.0.0.1:3306/"
        "electric_bike_detection?charset=utf8mb4"
    )
    jwt_secret: SecretStr = SecretStr("replace-with-a-long-random-secret")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=120, ge=1, le=1440)
    yolo_model_path: str = "weights/elevator_yolov8n-best.pt"
    yolo_device: str = "0"
    yolo_confidence: float = Field(default=0.05, ge=0.0, le=1.0)
    yolo_iou: float = Field(default=0.45, ge=0.0, le=1.0)
    yolo_image_size: int = Field(default=640, ge=32, le=2048)
    yolo_target_classes: str = "bicycle,e-bike"
    byte_track_high_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    byte_track_low_threshold: float = Field(default=0.10, ge=0.0, le=1.0)
    byte_track_new_track_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    byte_track_buffer: int = Field(default=30, ge=1)
    byte_track_match_threshold: float = Field(default=0.80, ge=0.0, le=1.0)
    violation_entry_frames: int = Field(default=5, ge=1)
    violation_effective_frames: int = Field(default=10, ge=1)
    violation_exit_frames: int = Field(default=10, ge=1)
    violation_lost_grace_frames: int = Field(default=5, ge=1)
    alarm_cooldown_seconds: int = Field(default=15, ge=0, le=300)
    alarm_confidence_threshold: float = Field(default=0.35, ge=0.0, le=1.0)
    max_upload_size_mb: int = Field(default=512, ge=1, le=10240)
    max_concurrent_detection_tasks: int = Field(default=1, ge=1, le=16)
    max_pending_detection_tasks: int = Field(default=10, ge=1, le=100)
    worker_commit_interval_seconds: int = Field(default=5, ge=1)
    websocket_result_interval_ms: int = Field(default=500, ge=100)
    stream_ticket_expire_seconds: int = Field(default=60, ge=10, le=600)
    websocket_auth_timeout_seconds: int = Field(default=5, ge=1, le=60)
    alarm_jpeg_quality: int = Field(default=85, ge=30, le=100)

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        env_prefix="APP_",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def target_class_names(self) -> frozenset[str]:
        return frozenset(
            normalize_class_name(class_name)
            for class_name in self.yolo_target_classes.split(",")
            if class_name.strip()
        )

    @model_validator(mode="after")
    def validate_tracking_configuration(self) -> "Settings":
        if self.byte_track_low_threshold >= self.byte_track_high_threshold:
            raise ValueError(
                "byte_track_low_threshold 必须小于 "
                "byte_track_high_threshold"
            )
        if not self.target_class_names:
            raise ValueError("yolo_target_classes 不能为空")
        if self.max_pending_detection_tasks < self.max_concurrent_detection_tasks:
            raise ValueError(
                "max_pending_detection_tasks 不能小于 "
                "max_concurrent_detection_tasks"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

