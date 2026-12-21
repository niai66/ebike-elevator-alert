import pytest

from app.ai.roi import RoiRegion, RoiValidationError
from app.ai.types import BoundingBox


def square_roi() -> RoiRegion:
    return RoiRegion.from_iterable(
        [
            [0.2, 0.2],
            [0.8, 0.2],
            [0.8, 0.8],
            [0.2, 0.8],
        ],
        min_overlap=0.15,
    )


def test_roi_hit_for_bbox_center_inside() -> None:
    evaluation = square_roi().evaluate(
        BoundingBox(40, 40, 60, 60),
        frame_width=100,
        frame_height=100,
    )

    assert evaluation.center_inside is True
    assert evaluation.overlap_ratio == pytest.approx(1.0)
    assert evaluation.is_hit is True


def test_roi_misses_bbox_outside() -> None:
    evaluation = square_roi().evaluate(
        BoundingBox(0, 0, 10, 10),
        frame_width=100,
        frame_height=100,
    )

    assert evaluation.center_inside is False
    assert evaluation.overlap_ratio == 0.0
    assert evaluation.is_hit is False


def test_roi_does_not_hit_when_center_is_outside() -> None:
    evaluation = square_roi().evaluate(
        BoundingBox(0, 40, 30, 60),
        frame_width=100,
        frame_height=100,
    )

    assert evaluation.center_inside is False
    assert evaluation.overlap_ratio == pytest.approx(1 / 3)
    assert evaluation.is_hit is False


def test_roi_rejects_invalid_normalized_points() -> None:
    with pytest.raises(RoiValidationError):
        RoiRegion.from_iterable([[0.0, 0.0], [1.2, 0.0], [0.5, 1.0]])

