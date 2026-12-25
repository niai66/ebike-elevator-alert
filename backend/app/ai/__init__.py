"""Detection and tracking interfaces."""

from app.ai.detector import YoloDetector
from app.ai.pipeline import DetectionPipeline
from app.ai.roi import (
    DoorLineEvaluation,
    DoorLineRegion,
    DoorZone,
    RoiRegion,
)
from app.ai.tracking import (
    ByteTrackAdapter,
    ClassAwareByteTrackAdapter,
    TrackedDetection,
)
from app.ai.types import BoundingBox, Detection, DetectionResult
from app.ai.violation import (
    CrossingDirection,
    EventAction,
    ViolationEvent,
    ViolationRuleConfig,
    ViolationState,
    ViolationStateMachine,
)

__all__ = [
    "ByteTrackAdapter",
    "ClassAwareByteTrackAdapter",
    "BoundingBox",
    "Detection",
    "DetectionPipeline",
    "DetectionResult",
    "DoorLineEvaluation",
    "DoorLineRegion",
    "DoorZone",
    "EventAction",
    "CrossingDirection",
    "RoiRegion",
    "TrackedDetection",
    "ViolationEvent",
    "ViolationRuleConfig",
    "ViolationState",
    "ViolationStateMachine",
    "YoloDetector",
]

