import numpy as np

from app.ai.pipeline import DetectionPipeline
from app.ai.roi import RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox, Detection, DetectionResult
from app.ai.violation import (
    EventAction,
    ViolationRuleConfig,
    ViolationStateMachine,
)


class FakeDetector:
    def detect(self, frame, **kwargs):
        del kwargs
        return DetectionResult(
            image_width=100,
            image_height=100,
            detections=[
                Detection(
                    class_id=1,
                    class_name="e-bike",
                    confidence=0.9,
                    bbox=BoundingBox(40, 40, 60, 60),
                )
            ],
            inference_ms=5.0,
        )


class FakeByteTrack:
    def update(self, detections, frame=None):
        detection = detections[0]
        return [
            TrackedDetection(
                track_id=3,
                class_id=detection.class_id,
                class_name=detection.class_name,
                confidence=detection.confidence,
                bbox=detection.bbox,
            )
        ]

    def close(self):
        pass


class HugeBoxDetector(FakeDetector):
    def detect(self, frame, **kwargs):
        del kwargs
        return DetectionResult(
            image_width=100,
            image_height=100,
            detections=[
                Detection(
                    class_id=1,
                    class_name="e-bike",
                    confidence=0.9,
                    bbox=BoundingBox(0, 0, 100, 100),
                )
            ],
        )


class RejectingByteTrack(FakeByteTrack):
    def update(self, detections, frame=None):
        assert detections == []
        return []


def test_pipeline_connects_detector_tracker_and_violation_state() -> None:
    roi = RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )
    machine = ViolationStateMachine(
        event_namespace="pipeline-test",
        roi=roi,
        config=ViolationRuleConfig(entry_frames=2),
    )
    pipeline = DetectionPipeline(
        detector=FakeDetector(),
        tracker=FakeByteTrack(),
        roi=roi,
        state_machine=machine,
    )
    frame = np.zeros((100, 100, 3), dtype=np.uint8)

    first = pipeline.process_frame(
        frame,
        frame_index=0,
        video_time_ms=0.0,
    )
    second = pipeline.process_frame(
        frame,
        frame_index=1,
        video_time_ms=100.0,
    )

    assert first.tracks[0].track_id == 3
    assert [event.action for event in first.events] == [
        EventAction.STARTED
    ]
    assert [event.action for event in second.events] == [
        EventAction.CONFIRMED
    ]
    assert second.events[0].event_key == "pipeline-test:3:0"


def test_pipeline_drops_implausibly_large_boxes() -> None:
    roi = RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )
    pipeline = DetectionPipeline(
        detector=HugeBoxDetector(),
        tracker=RejectingByteTrack(),
        roi=roi,
        state_machine=ViolationStateMachine(
            event_namespace="large-box-test",
            roi=roi,
        ),
    )

    result = pipeline.process_frame(
        np.zeros((100, 100, 3), dtype=np.uint8),
        frame_index=0,
        video_time_ms=0.0,
    )

    assert result.detections == []
    assert result.tracks == []

