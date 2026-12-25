import pytest

from app.ai.roi import (
    DoorLineRegion,
    DoorZone,
    RoiRegion,
    RoiValidationError,
)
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


def floor_roi_with_door_line() -> RoiRegion:
    return RoiRegion.from_iterable(
        [[0.45, 0.55], [0.95, 0.55], [0.95, 0.95], [0.45, 0.95]],
        door_line=DoorLineRegion(
            start=(0.10, 0.50),
            end=(0.90, 0.50),
            margin=0.02,
        ),
    )


def test_door_line_uses_bbox_bottom_center_and_preserves_inside_side() -> None:
    region = floor_roi_with_door_line()
    bbox = BoundingBox(60, 10, 80, 70)

    evaluation = region.evaluate_door_line(bbox, 100, 100)
    legacy = region.evaluate(bbox, 100, 100)

    assert legacy.center_inside is False
    assert evaluation.reference_point == pytest.approx((70.0, 70.0))
    assert evaluation.zone == DoorZone.INSIDE
    assert evaluation.reference_inside_roi is True
    assert evaluation.is_inside is True


def test_door_line_distinguishes_outside_and_boundary() -> None:
    region = floor_roi_with_door_line()

    outside = region.evaluate_door_line(
        BoundingBox(60, 5, 80, 35),
        100,
        100,
    )
    boundary = region.evaluate_door_line(
        BoundingBox(60, 5, 80, 49),
        100,
        100,
    )

    assert outside.zone == DoorZone.OUTSIDE
    assert outside.is_outside is True
    assert outside.is_inside is False
    assert boundary.zone == DoorZone.BOUNDARY
    assert boundary.is_inside is False


def test_roi_door_line_round_trip_and_legacy_compatibility() -> None:
    region = floor_roi_with_door_line()
    restored = RoiRegion.from_dict(region.to_dict())

    assert restored.door_line == region.door_line
    legacy = RoiRegion.from_dict(
        {
            "points": [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8]],
            "min_overlap": 0.15,
        }
    )
    assert legacy.door_line is None


def test_invalid_door_line_is_rejected() -> None:
    with pytest.raises(RoiValidationError):
        DoorLineRegion(start=(0.5, 0.5), end=(0.5, 0.5))
    with pytest.raises(RoiValidationError):
        DoorLineRegion(start=(0.5, 0.5), end=(0.6, 0.5), margin=0.3)

