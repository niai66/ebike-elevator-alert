import numpy as np

from app.ai.types import BoundingBox, Detection, DetectionResult
from app.ai.visualizer import DetectionVisualizer


def test_visualizer_draws_detection_on_copy() -> None:
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    result = DetectionResult(
        image_width=320,
        image_height=240,
        detections=[
            Detection(
                class_id=1,
                class_name="motorcycle",
                confidence=0.9,
                bbox=BoundingBox(20, 30, 180, 210),
            )
        ],
    )

    output = DetectionVisualizer().draw(frame, result)

    assert output.shape == frame.shape
    assert output is not frame
    assert np.count_nonzero(frame) == 0
    assert np.count_nonzero(output) > 0

