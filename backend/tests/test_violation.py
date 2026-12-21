from app.ai.roi import RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox
from app.ai.violation import (
    ViolationRuleConfig,
    ViolationState,
    ViolationStateMachine,
)


def roi() -> RoiRegion:
    return RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )


def track(
    bbox: BoundingBox,
    *,
    track_id: int = 1,
    class_name: str = "motorcycle",
    confidence: float = 0.9,
) -> TrackedDetection:
    return TrackedDetection(
        track_id=track_id,
        class_id=1 if class_name == "motorcycle" else 0,
        class_name=class_name,
        confidence=confidence,
        bbox=bbox,
    )


def update(
    machine: ViolationStateMachine,
    current_track: TrackedDetection | None,
    frame_index: int,
):
    return machine.update(
        [current_track] if current_track is not None else [],
        frame_width=100,
        frame_height=100,
        frame_index=frame_index,
        video_time_ms=frame_index * 100.0,
    )


def test_violation_event_is_emitted_once_and_reentry_gets_new_key() -> None:
    machine = ViolationStateMachine(
        event_namespace="task-1",
        roi=roi(),
        config=ViolationRuleConfig(
            entry_frames=3,
            exit_frames=2,
            lost_grace_frames=2,
            alarm_cooldown_ms=0,
        ),
    )
    inside = track(BoundingBox(40, 40, 60, 60))
    outside = track(BoundingBox(0, 0, 10, 10))

    assert update(machine, inside, 1) == []
    assert update(machine, inside, 2) == []
    first_events = update(machine, inside, 3)

    assert len(first_events) == 1
    assert first_events[0].event_key == "task-1:1:0"
    assert machine.state_for(1) == ViolationState.ALARM
    assert update(machine, inside, 4) == []

    assert update(machine, outside, 5) == []
    assert update(machine, outside, 6) == []
    assert machine.state_for(1) == ViolationState.RESET

    assert update(machine, inside, 7) == []
    assert update(machine, inside, 8) == []
    second_events = update(machine, inside, 9)

    assert len(second_events) == 1
    assert second_events[0].event_key == "task-1:1:1"


def test_missing_target_resets_after_lost_grace() -> None:
    machine = ViolationStateMachine(
        event_namespace="task-2",
        roi=roi(),
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=2,
            lost_grace_frames=2,
            alarm_cooldown_ms=0,
        ),
    )
    inside = track(BoundingBox(40, 40, 60, 60), track_id=5)

    assert len(update(machine, inside, 1)) == 1
    assert update(machine, None, 2) == []
    assert update(machine, None, 3) == []
    assert machine.state_for(5) == ViolationState.RESET


def test_low_confidence_track_does_not_trigger_alarm() -> None:
    machine = ViolationStateMachine(
        event_namespace="low-confidence",
        roi=roi(),
        config=ViolationRuleConfig(
            entry_frames=1,
            min_alarm_confidence=0.35,
        ),
    )
    weak_track = track(
        BoundingBox(40, 40, 60, 60),
        confidence=0.2,
    )

    events = update(machine, weak_track, 1)

    assert events == []
    assert machine.state_for(1) == ViolationState.DETECTED

