"""Detection and tracking interfaces."""

from app.ai.detector import YoloDetector
from app.ai.pipeline import DetectionPipeline
from app.ai.roi import RoiRegion
from app.ai.tracking import (
    ByteTrackAdapter,
    ClassAwareByteTrackAdapter,
    TrackedDetection,
)
from app.ai.types import BoundingBox, Detection, DetectionResult
from app.ai.violation import (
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
    "RoiRegion",
    "TrackedDetection",
    "ViolationEvent",
    "ViolationRuleConfig",
    "ViolationState",
    "ViolationStateMachine",
    "YoloDetector",
]

