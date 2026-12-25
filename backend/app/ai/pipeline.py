from dataclasses import dataclass

import numpy as np

from app.ai.detector import YoloDetector
from app.ai.roi import RoiRegion
from app.ai.tracking import ByteTrackAdapter, TrackedDetection
from app.ai.types import Detection
from app.ai.violation import ViolationEvent, ViolationStateMachine


@dataclass(frozen=True, slots=True)
class PipelineFrameResult:
    frame_index: int
    video_time_ms: float
    detections: list[Detection]
    tracks: list[TrackedDetection]
    display_tracks: list[TrackedDetection]
    events: list[ViolationEvent]
    inference_ms: float


class DetectionPipeline:
    """Compose YOLO detection, ByteTrack tracking and ROI violation rules."""

    def __init__(
        self,
        *,
        detector: YoloDetector,
        tracker: ByteTrackAdapter,
        roi: RoiRegion,
        state_machine: ViolationStateMachine,
        confidence: float | None = None,
        iou: float | None = None,
        image_size: int | None = None,
        allowed_class_names: set[str] | None = None,
        max_box_area_ratio: float = 0.60,
    ) -> None:
        self.detector = detector
        self.tracker = tracker
        self.roi = roi
        self.state_machine = state_machine
        self.confidence = confidence
        self.iou = iou
        self.image_size = image_size
        self.allowed_class_names = allowed_class_names
        if not 0.0 < max_box_area_ratio <= 1.0:
            raise ValueError("max_box_area_ratio 必须位于 0 到 1")
        self.max_box_area_ratio = max_box_area_ratio

    def process_frame(
        self,
        frame: np.ndarray,
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> PipelineFrameResult:
        detection_result = self.detector.detect(
            frame,
            confidence=self.confidence,
            iou=self.iou,
            image_size=self.image_size,
        )
        detections = detection_result.detections
        if self.allowed_class_names is not None:
            detections = [
                detection
                for detection in detections
                if detection.class_name in self.allowed_class_names
            ]
        frame_area = max(1, frame.shape[0] * frame.shape[1])
        detections = [
            detection
            for detection in detections
            if detection.bbox.area / frame_area <= self.max_box_area_ratio
        ]
        tracks = self.tracker.update(
            detections,
            frame=frame,
        )
        display_method = getattr(self.tracker, "display_tracks", None)
        display_tracks = (
            display_method()
            if callable(display_method)
            else list(tracks)
        )
        height, width = frame.shape[:2]
        events = self.state_machine.update(
            tracks,
            frame_width=width,
            frame_height=height,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
        )
        return PipelineFrameResult(
            frame_index=frame_index,
            video_time_ms=video_time_ms,
            detections=detections,
            tracks=tracks,
            display_tracks=display_tracks,
            events=events,
            inference_ms=detection_result.inference_ms,
        )

    def close(self) -> None:
        self.tracker.close()
        self.state_machine.reset()

    def finish(
        self,
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        return self.state_machine.finish(
            frame_index=frame_index,
            video_time_ms=video_time_ms,
        )

