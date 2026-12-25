from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class WorkerRuntimeConfig:
    source_id: int
    model_path: str
    confidence: float
    iou: float
    image_size: int
    device: str
    frame_interval: int
    target_classes: tuple[str, ...]
    track_high_threshold: float
    track_low_threshold: float
    track_new_threshold: float
    track_buffer: int
    track_match_threshold: float
    entry_frames: int
    exit_frames: int
    lost_grace_frames: int
    alarm_cooldown_seconds: int
    alarm_confidence_threshold: float
    db_commit_interval_seconds: int
    websocket_result_interval_ms: int
    alarm_jpeg_quality: int
    detect_initial_inside: bool = False
    effective_frames: int = 10

    def to_snapshot(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["target_classes"] = list(self.target_classes)
        return payload

    @classmethod
    def from_snapshot(cls, payload: dict[str, Any]) -> "WorkerRuntimeConfig":
        values = dict(payload)
        values["target_classes"] = tuple(values["target_classes"])
        return cls(**values)

