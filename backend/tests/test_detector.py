from types import SimpleNamespace

import numpy as np
import pytest

from app.ai.detector import DetectorError, YoloDetector, resolve_model_reference


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def detach(self):
        return self

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeBoxes:
    xyxy = FakeTensor(
        [
            [10.0, 20.0, 80.0, 120.0],
            [30.0, 40.0, 60.0, 90.0],
        ]
    )
    conf = FakeTensor([0.91, 0.83])
    cls = FakeTensor([1.0, 2.0])

    def __len__(self):
        return 2


class FakeModel:
    names = {0: "bicycle", 1: "motorcycle", 2: "person"}

    def predict(self, **kwargs):
        result = SimpleNamespace(
            boxes=FakeBoxes(),
            names=self.names,
            orig_shape=(480, 640),
            speed={"inference": 12.5},
        )
        return [result]


def test_detector_normalizes_and_filters_results() -> None:
    detector = YoloDetector(
        "elevator_yolov8n-best.pt",
        allowed_class_names={"motorcycle"},
        model_factory=lambda reference: FakeModel(),
    )

    result = detector.detect(np.zeros((480, 640, 3), dtype=np.uint8))

    assert result.image_width == 640
    assert result.image_height == 480
    assert result.inference_ms == 12.5
    assert len(result.detections) == 1
    assert result.detections[0].class_name == "motorcycle"
    assert result.detections[0].bbox.center == (45.0, 70.0)


def test_detector_rejects_missing_project_weight_path() -> None:
    with pytest.raises(DetectorError):
        resolve_model_reference("weights/not-found.pt")


def test_detector_keeps_bare_pretrained_model_name() -> None:
    assert resolve_model_reference("elevator_yolov8n-best.pt") == "elevator_yolov8n-best.pt"

