from app.ai.roi import RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox
from app.ai.violation import (
    EventAction,
    ViolationRuleConfig,
    ViolationStateMachine,
)


def test_different_tracks_are_not_suppressed_by_class_cooldown() -> None:
    roi = RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )
    machine = ViolationStateMachine(
        event_namespace="cooldown-test",
        roi=roi,
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=1,
            lost_grace_frames=5,
            alarm_cooldown_ms=10_000,
        ),
    )

    def track(track_id: int) -> TrackedDetection:
        return TrackedDetection(
            track_id=track_id,
            class_id=1,
            class_name="e-bike",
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
    second = machine.update(
        [track(2)],
        frame_width=100,
        frame_height=100,
        frame_index=2,
        video_time_ms=1_000,
    )

    assert [event.action for event in first] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]
    assert [event.action for event in second] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]
    assert first[0].event_key == "cooldown-test:1:0"
    assert second[0].event_key == "cooldown-test:2:0"
