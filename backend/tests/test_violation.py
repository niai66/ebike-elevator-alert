from app.ai.roi import DoorLineRegion, RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox
from app.ai.violation import (
    CrossingDirection,
    EventAction,
    ViolationRuleConfig,
    ViolationState,
    ViolationStateMachine,
)


def legacy_roi() -> RoiRegion:
    return RoiRegion.from_iterable(
        [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    )


def door_roi() -> RoiRegion:
    return RoiRegion.from_iterable(
        [[0.45, 0.55], [0.95, 0.55], [0.95, 0.95], [0.45, 0.95]],
        door_line=DoorLineRegion(
            start=(0.10, 0.50),
            end=(0.90, 0.50),
            margin=0.02,
        ),
    )


def track(
    bbox: BoundingBox,
    *,
    track_id: int = 1,
    class_name: str = "e-bike",
    confidence: float = 0.9,
) -> TrackedDetection:
    return TrackedDetection(
        track_id=track_id,
        class_id=1 if class_name == "e-bike" else 0,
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


OUTSIDE = BoundingBox(60, 5, 80, 35)
BOUNDARY = BoundingBox(60, 5, 80, 49)
INSIDE = BoundingBox(60, 10, 80, 70)


def test_door_line_crossing_confirms_closes_and_reentry_gets_new_key() -> None:
    machine = ViolationStateMachine(
        event_namespace="door-test",
        roi=door_roi(),
        config=ViolationRuleConfig(
            entry_frames=2,
            effective_frames=1,
            exit_frames=2,
            lost_grace_frames=2,
        ),
    )
    outside = track(OUTSIDE)
    boundary = track(BOUNDARY)
    inside = track(INSIDE)

    assert update(machine, outside, 1) == []
    assert machine.state_for(1) == ViolationState.OUTSIDE
    assert update(machine, boundary, 2) == []
    assert machine.state_for(1) == ViolationState.ENTERING

    started = update(machine, inside, 3)
    assert len(started) == 1
    assert started[0].event_key == "door-test:1:0"
    assert started[0].action == EventAction.STARTED
    assert started[0].direction == CrossingDirection.INBOUND
    assert started[0].door_line_evaluation is not None
    assert started[0].door_line_evaluation.is_inside is True
    assert machine.state_for(1) == ViolationState.INSIDE

    confirmed = update(machine, inside, 4)
    assert len(confirmed) == 1
    assert confirmed[0].action == EventAction.CONFIRMED
    assert confirmed[0].event_key == "door-test:1:0"
    assert machine.state_for(1) == ViolationState.ALARM

    effective = update(machine, inside, 5)
    assert [item.action for item in effective] == [EventAction.EFFECTIVE]
    assert machine.state_for(1) == ViolationState.EFFECTIVE
    assert update(machine, outside, 6) == []
    assert machine.state_for(1) == ViolationState.LEAVING
    closed = update(machine, outside, 7)
    assert len(closed) == 1
    assert closed[0].action == EventAction.CLOSED
    assert closed[0].direction == CrossingDirection.OUTBOUND
    assert machine.state_for(1) == ViolationState.CLOSED

    assert update(machine, outside, 8) == []
    assert machine.state_for(1) == ViolationState.OUTSIDE
    second_started = update(machine, inside, 9)
    assert len(second_started) == 1
    assert second_started[0].action == EventAction.STARTED
    assert second_started[0].event_key == "door-test:1:1"


def test_pending_event_is_cancelled_when_target_returns_outside() -> None:
    machine = ViolationStateMachine(
        event_namespace="cancel-test",
        roi=door_roi(),
        config=ViolationRuleConfig(entry_frames=5, exit_frames=2),
    )
    outside = track(OUTSIDE)

    assert update(machine, outside, 1) == []
    started = update(machine, track(INSIDE), 2)
    assert started[0].action == EventAction.STARTED
    cancelled = update(machine, outside, 3)

    assert len(cancelled) == 1
    assert cancelled[0].action == EventAction.CANCELLED
    assert cancelled[0].direction == CrossingDirection.OUTBOUND
    assert cancelled[0].event_key == "cancel-test:1:0"
    assert machine.state_for(1) == ViolationState.CANCELLED


def test_low_confidence_inside_observation_does_not_start_event() -> None:
    machine = ViolationStateMachine(
        event_namespace="low-confidence",
        roi=door_roi(),
        config=ViolationRuleConfig(entry_frames=1),
    )
    assert update(machine, track(OUTSIDE), 1) == []
    events = update(
        machine,
        track(INSIDE, confidence=0.2),
        2,
    )

    assert events == []
    assert machine.state_for(1) == ViolationState.OUTSIDE


def test_missing_provisional_target_revokes_event_after_lost_grace() -> None:
    machine = ViolationStateMachine(
        event_namespace="missing-test",
        roi=door_roi(),
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=2,
            lost_grace_frames=2,
        ),
    )
    assert update(machine, track(OUTSIDE), 1) == []
    transitions = update(machine, track(INSIDE), 2)
    assert [item.action for item in transitions] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]
    assert update(machine, None, 3) == []
    revoked = update(machine, None, 4)

    assert len(revoked) == 1
    assert revoked[0].action == EventAction.REVOKED
    assert machine.state_for(1) == ViolationState.REVOKED


def test_finish_cancels_pending_events() -> None:
    machine = ViolationStateMachine(
        event_namespace="finish-test",
        roi=door_roi(),
        config=ViolationRuleConfig(entry_frames=5),
    )
    assert update(machine, track(OUTSIDE, track_id=1), 1) == []
    assert update(machine, track(INSIDE, track_id=1), 2)[0].action == (
        EventAction.STARTED
    )
    assert update(machine, track(OUTSIDE, track_id=2), 3) == []
    transitions = update(machine, track(INSIDE, track_id=2), 4)
    assert transitions[0].action == EventAction.STARTED

    finished = machine.finish(frame_index=5, video_time_ms=500.0)

    assert [event.action for event in finished] == [
        EventAction.CANCELLED,
        EventAction.CANCELLED,
    ]
    assert [event.event_key for event in finished] == [
        "finish-test:1:0",
        "finish-test:2:0",
    ]


def test_legacy_roi_mode_still_emits_lifecycle_transitions() -> None:
    machine = ViolationStateMachine(
        event_namespace="legacy-test",
        roi=legacy_roi(),
        config=ViolationRuleConfig(
            entry_frames=3,
            exit_frames=2,
            lost_grace_frames=2,
        ),
    )
    inside = track(BoundingBox(40, 40, 60, 60))
    outside = track(BoundingBox(0, 0, 10, 10))

    assert [e.action for e in update(machine, inside, 1)] == [
        EventAction.STARTED
    ]
    assert update(machine, inside, 2) == []
    confirmed = update(machine, inside, 3)
    assert confirmed[0].action == EventAction.CONFIRMED
    assert machine.state_for(1) == ViolationState.ALARM

    assert update(machine, outside, 4) == []
    closed = update(machine, outside, 5)
    assert closed[0].action == EventAction.CLOSED
    assert machine.state_for(1) == ViolationState.CLOSED


def test_track_id_switch_inside_cabin_does_not_emit_duplicate_event() -> None:
    machine = ViolationStateMachine(
        event_namespace="id-switch-test",
        roi=door_roi(),
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=5,
            lost_grace_frames=2,
        ),
    )
    assert update(machine, track(OUTSIDE, track_id=1), 1) == []
    confirmed = update(machine, track(INSIDE, track_id=1), 2)
    assert [event.action for event in confirmed] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]

    replacement = update(machine, track(INSIDE, track_id=2), 3)
    assert replacement == []
    assert machine.state_for(2) == ViolationState.INSIDE

    closed = update(machine, None, 4)
    assert [event.event_key for event in closed] == ["id-switch-test:1:0"]
    assert all(event.track_id == 1 for event in closed)


def test_file_task_can_confirm_target_already_inside() -> None:
    machine = ViolationStateMachine(
        event_namespace="initial-inside-test",
        roi=door_roi(),
        config=ViolationRuleConfig(
            entry_frames=2,
            exit_frames=2,
            detect_initial_inside=True,
        ),
    )

    started = update(machine, track(INSIDE), 1)
    assert [event.action for event in started] == [EventAction.STARTED]

    confirmed = update(machine, track(INSIDE), 2)
    assert [event.action for event in confirmed] == [EventAction.CONFIRMED]
    assert machine.state_for(1) == ViolationState.ALARM


def test_reidentified_track_inside_does_not_duplicate_confirmed_alarm() -> None:
    machine = ViolationStateMachine(
        event_namespace="reidentification-test",
        roi=door_roi(),
        config=ViolationRuleConfig(
            entry_frames=1,
            exit_frames=2,
            lost_grace_frames=2,
            detect_initial_inside=True,
        ),
    )

    first = update(machine, track(INSIDE, track_id=1), 1)
    assert [event.action for event in first] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]
    assert update(machine, None, 2) == []
    closed = update(machine, None, 3)
    assert [event.action for event in closed] == [EventAction.REVOKED]

    # ByteTrack may assign a new ID while the same vehicle is still in the cabin.
    assert update(machine, track(INSIDE, track_id=11), 4) == []

    # A real new entry is allowed after the new track is observed outside.
    assert update(machine, track(OUTSIDE, track_id=11), 5) == []
    reentry = update(machine, track(INSIDE, track_id=11), 6)
    assert [event.action for event in reentry] == [
        EventAction.STARTED,
        EventAction.CONFIRMED,
    ]
    assert all(event.track_id == 11 for event in reentry)
