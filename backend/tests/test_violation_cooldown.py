from app.ai.roi import RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox
from app.ai.violation import ViolationRuleConfig, ViolationStateMachine


def test_new_track_id_is_suppressed_during_same_class_cooldown() -> None:
    roi = RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )
    machine = ViolationStateMachine(
        event_namespace="cooldown-test",
        roi=roi,
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=1,
            lost_grace_frames=1,
            alarm_cooldown_ms=10_000,
        ),
    )

    def track(track_id: int) -> TrackedDetection:
        return TrackedDetection(
            track_id=track_id,
            class_id=1,
            class_name="motorcycle",
            confidence=0.8,
            bbox=BoundingBox(40, 40, 60, 60),
        )

    first = machine.update(
        [track(1)],
        frame_width=100,
        frame_height=100,
        frame_index=1,
        video_time_ms=0,
    )
    duplicate = machine.update(
        [track(2)],
        frame_width=100,
        frame_height=100,
        frame_index=2,
        video_time_ms=1_000,
    )

    assert len(first) == 1
    assert duplicate == []

