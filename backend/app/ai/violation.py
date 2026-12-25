from dataclasses import dataclass, field
from enum import Enum

from app.ai.roi import (
    DoorLineEvaluation,
    DoorZone,
    RoiEvaluation,
    RoiRegion,
)
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox


class ViolationState(str, Enum):
    OUTSIDE = "OUTSIDE"
    ENTERING = "ENTERING"
    INSIDE = "INSIDE"
    ALARM = "ALARM"
    EFFECTIVE = "EFFECTIVE"
    LEAVING = "LEAVING"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"
    REVOKED = "REVOKED"


class EventAction(str, Enum):
    STARTED = "started"
    CONFIRMED = "confirmed"
    EFFECTIVE = "effective"
    REVOKED = "revoked"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class CrossingDirection(str, Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ViolationRuleConfig:
    candidate_class_names: frozenset[str] = field(
        default_factory=lambda: frozenset({"bicycle", "e-bike"})
    )
    entry_frames: int = 5
    effective_frames: int = 10
    exit_frames: int = 10
    lost_grace_frames: int = 5
    alarm_cooldown_ms: int = 5_000
    min_alarm_confidence: float = 0.35
    detect_initial_inside: bool = False

    def __post_init__(self) -> None:
        if not self.candidate_class_names:
            raise ValueError("candidate_class_names 不能为空")
        if self.entry_frames < 1:
            raise ValueError("entry_frames 必须大于 0")
        if self.effective_frames < 1:
            raise ValueError("effective_frames 必须大于 0")
        if self.exit_frames < 1:
            raise ValueError("exit_frames 必须大于 0")
        if self.lost_grace_frames < 1:
            raise ValueError("lost_grace_frames 必须大于 0")
        if self.alarm_cooldown_ms < 0:
            raise ValueError("alarm_cooldown_ms 不能小于 0")
        if not 0.0 <= self.min_alarm_confidence <= 1.0:
            raise ValueError("min_alarm_confidence 必须位于 0 到 1")


@dataclass(frozen=True, slots=True)
class ViolationEvent:
    event_key: str
    track_id: int
    class_id: int
    class_name: str
    confidence: float
    bbox: BoundingBox
    roi_evaluation: RoiEvaluation | None
    door_line_evaluation: DoorLineEvaluation | None
    frame_index: int
    video_time_ms: float
    event_seq: int
    action: EventAction
    direction: CrossingDirection
    state: ViolationState
    status_reason: str = ""


@dataclass(frozen=True, slots=True)
class _ActiveEvent:
    event_key: str
    first_frame_index: int
    first_video_time_ms: float


@dataclass(slots=True)
class _TrackState:
    state: ViolationState = ViolationState.OUTSIDE
    armed: bool = False
    hit_streak: int = 0
    effective_streak: int = 0
    exit_streak: int = 0
    lost_frames: int = 0
    event_seq: int = 0
    is_effective: bool = False
    status_reason: str = ""
    active_event: _ActiveEvent | None = None
    last_class_id: int = -1
    last_class_name: str = ""
    last_confidence: float = 0.0
    last_bbox: BoundingBox | None = None
    last_roi_evaluation: RoiEvaluation | None = None
    last_door_line_evaluation: DoorLineEvaluation | None = None


class ViolationStateMachine:
    def __init__(
        self,
        *,
        event_namespace: str,
        roi: RoiRegion,
        config: ViolationRuleConfig | None = None,
    ) -> None:
        if not event_namespace:
            raise ValueError("event_namespace 不能为空")
        self.event_namespace = event_namespace
        self.roi = roi
        self.config = config or ViolationRuleConfig()
        self._states: dict[int, _TrackState] = {}
        self._confirmed_class_names: set[str] = set()

    def update(
        self,
        tracks: list[TrackedDetection],
        *,
        frame_width: int,
        frame_height: int,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        events: list[ViolationEvent] = []
        seen_track_ids: set[int] = set()

        for track in tracks:
            if track.class_name not in self.config.candidate_class_names:
                continue

            seen_track_ids.add(track.track_id)
            state = self._states.setdefault(track.track_id, _TrackState())
            if state.state in {
                ViolationState.CLOSED,
                ViolationState.CANCELLED,
            }:
                state.state = ViolationState.OUTSIDE

            state.lost_frames = 0
            state.last_class_id = track.class_id
            state.last_class_name = track.class_name
            state.last_confidence = track.confidence
            state.last_bbox = track.bbox
            roi_evaluation = self.roi.evaluate(
                track.bbox,
                frame_width,
                frame_height,
            )
            door_line_evaluation = (
                self.roi.evaluate_door_line(
                    track.bbox,
                    frame_width,
                    frame_height,
                )
                if self.roi.door_line is not None
                else None
            )
            state.last_roi_evaluation = roi_evaluation
            state.last_door_line_evaluation = door_line_evaluation

            events.extend(
                self._advance(
                    state,
                    track,
                    roi_evaluation=roi_evaluation,
                    door_line_evaluation=door_line_evaluation,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
            )

        events.extend(
            self._advance_missing_states(
                seen_track_ids,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
        )
        return events

    def finish(
        self,
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        events: list[ViolationEvent] = []
        for track_id in sorted(self._states):
            state = self._states[track_id]
            if state.active_event is None:
                continue
            confirmed = state.state in {
                ViolationState.ALARM,
                ViolationState.EFFECTIVE,
                ViolationState.LEAVING,
            }
            if state.active_event is None:
                continue
            if confirmed and state.is_effective:
                action = EventAction.CLOSED
                terminal_state = ViolationState.CLOSED
            elif confirmed:
                action = EventAction.REVOKED
                terminal_state = ViolationState.REVOKED
            else:
                action = EventAction.CANCELLED
                terminal_state = ViolationState.CANCELLED
            events.append(
                self._build_transition(
                    state,
                    action=action,
                    direction=CrossingDirection.UNKNOWN,
                    new_state=terminal_state,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
            )
            self._end_active_event(state, terminal_state)
        return events

    def state_for(self, track_id: int) -> ViolationState | None:
        state = self._states.get(track_id)
        return state.state if state is not None else None

    def reset(self) -> None:
        self._states.clear()
        self._confirmed_class_names.clear()

    def _advance(
        self,
        state: _TrackState,
        track: TrackedDetection,
        *,
        roi_evaluation: RoiEvaluation,
        door_line_evaluation: DoorLineEvaluation | None,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        if door_line_evaluation is None:
            return self._advance_legacy_roi(
                state,
                track,
                roi_evaluation=roi_evaluation,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
        return self._advance_door_line(
            state,
            track,
            roi_evaluation=roi_evaluation,
            door_line_evaluation=door_line_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
        )

    def _advance_door_line(
        self,
        state: _TrackState,
        track: TrackedDetection,
        *,
        roi_evaluation: RoiEvaluation,
        door_line_evaluation: DoorLineEvaluation,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        confident = (
            track.confidence >= self.config.min_alarm_confidence
        )
        qualified_inside = confident and door_line_evaluation.is_inside
        qualified_outside = confident and door_line_evaluation.is_outside

        if state.active_event is None:
            if qualified_outside:
                state.armed = True
                state.state = ViolationState.OUTSIDE
                state.hit_streak = 0
                state.exit_streak = 0
                return []
            if qualified_inside and (
                state.armed
                or (
                    self.config.detect_initial_inside
                    and track.class_name not in self._confirmed_class_names
                )
            ):
                events = [
                    self._start_event(
                        state,
                        track,
                        roi_evaluation=roi_evaluation,
                        door_line_evaluation=door_line_evaluation,
                        frame_index=frame_index,
                        video_time_ms=video_time_ms,
                    )
                ]
                if self.config.entry_frames <= 1:
                    events.append(
                        self._confirm_event(
                            state,
                            track,
                            roi_evaluation=roi_evaluation,
                            door_line_evaluation=door_line_evaluation,
                            frame_index=frame_index,
                            video_time_ms=video_time_ms,
                        )
                    )
                return events
            if state.armed and door_line_evaluation.zone == DoorZone.BOUNDARY:
                state.state = ViolationState.ENTERING
            elif confident and door_line_evaluation.zone == DoorZone.INSIDE:
                state.state = ViolationState.INSIDE
            else:
                state.state = ViolationState.OUTSIDE
            return []

        if state.state in {
            ViolationState.ALARM,
            ViolationState.EFFECTIVE,
            ViolationState.LEAVING,
        }:
            if state.is_effective:
                if qualified_inside:
                    state.state = ViolationState.EFFECTIVE
                    state.exit_streak = 0
                    return []
                state.state = ViolationState.LEAVING
                state.exit_streak += 1
                if state.exit_streak >= self.config.exit_frames:
                    event = self._build_transition(
                        state,
                        action=EventAction.CLOSED,
                        direction=CrossingDirection.OUTBOUND if qualified_outside else CrossingDirection.UNKNOWN,
                        new_state=ViolationState.CLOSED,
                        frame_index=frame_index,
                        video_time_ms=video_time_ms,
                    )
                    self._end_active_event(state, ViolationState.CLOSED)
                    state.armed = qualified_outside
                    return [event]
                return []

            if qualified_inside:
                state.state = ViolationState.ALARM
                state.exit_streak = 0
                state.effective_streak += 1
                if state.effective_streak >= self.config.effective_frames:
                    state.state = ViolationState.EFFECTIVE
                    state.is_effective = True
                    return [
                        self._build_transition(
                            state,
                            action=EventAction.EFFECTIVE,
                            direction=CrossingDirection.INBOUND,
                            new_state=ViolationState.EFFECTIVE,
                            frame_index=frame_index,
                            video_time_ms=video_time_ms,
                        )
                    ]
                return []
            state.state = ViolationState.LEAVING
            state.exit_streak += 1
            if state.exit_streak >= self.config.exit_frames:
                state.status_reason = "短时间内退出，暂定告警撤销"
                event = self._build_transition(
                    state,
                    action=EventAction.REVOKED,
                    direction=CrossingDirection.OUTBOUND if qualified_outside else CrossingDirection.UNKNOWN,
                    new_state=ViolationState.REVOKED,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
                self._end_active_event(state, ViolationState.REVOKED)
                state.armed = False
                return [event]
            state.hit_streak = 0
            return []

        if qualified_inside:
            state.state = ViolationState.INSIDE
            state.exit_streak = 0
            state.hit_streak += 1
            if state.hit_streak >= self.config.entry_frames:
                return [
                    self._confirm_event(
                        state,
                        track,
                        roi_evaluation=roi_evaluation,
                        door_line_evaluation=door_line_evaluation,
                        frame_index=frame_index,
                        video_time_ms=video_time_ms,
                    )
                ]
            return []

        if qualified_outside:
            event = self._build_transition(
                state,
                action=EventAction.CANCELLED,
                direction=CrossingDirection.OUTBOUND,
                new_state=ViolationState.CANCELLED,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
            self._end_active_event(state, ViolationState.CANCELLED)
            state.armed = True
            return [event]

        state.state = ViolationState.ENTERING
        state.hit_streak = 0
        state.exit_streak += 1
        if state.exit_streak >= self.config.exit_frames:
            event = self._build_transition(
                state,
                action=EventAction.CANCELLED,
                direction=CrossingDirection.UNKNOWN,
                new_state=ViolationState.CANCELLED,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
            self._end_active_event(state, ViolationState.CANCELLED)
            state.armed = False
            return [event]
        return []

    def _advance_legacy_roi(
        self,
        state: _TrackState,
        track: TrackedDetection,
        *,
        roi_evaluation: RoiEvaluation,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        qualified_inside = (
            roi_evaluation.is_hit
            and track.confidence >= self.config.min_alarm_confidence
        )

        if state.active_event is None:
            if not qualified_inside:
                state.state = ViolationState.OUTSIDE
                return []
            events = [
                self._start_event(
                    state,
                    track,
                    roi_evaluation=roi_evaluation,
                    door_line_evaluation=None,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                    direction=CrossingDirection.UNKNOWN,
                )
            ]
            if self.config.entry_frames <= 1:
                events.append(
                    self._confirm_event(
                        state,
                        track,
                        roi_evaluation=roi_evaluation,
                        door_line_evaluation=None,
                        frame_index=frame_index,
                        video_time_ms=video_time_ms,
                    )
                )
            return events

        if state.state in {ViolationState.ALARM, ViolationState.LEAVING}:
            if qualified_inside:
                state.state = ViolationState.ALARM
                state.exit_streak = 0
                return []
            state.state = ViolationState.LEAVING
            state.exit_streak += 1
            if state.exit_streak >= self.config.exit_frames:
                event = self._build_transition(
                    state,
                    action=EventAction.CLOSED,
                    direction=CrossingDirection.UNKNOWN,
                    new_state=ViolationState.CLOSED,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
                self._end_active_event(state, ViolationState.CLOSED)
                return [event]
            return []

        if qualified_inside:
            state.state = ViolationState.INSIDE
            state.exit_streak = 0
            state.hit_streak += 1
            if state.hit_streak >= self.config.entry_frames:
                return [
                    self._confirm_event(
                        state,
                        track,
                        roi_evaluation=roi_evaluation,
                        door_line_evaluation=None,
                        frame_index=frame_index,
                        video_time_ms=video_time_ms,
                    )
                ]
            return []

        state.state = ViolationState.ENTERING
        state.hit_streak = 0
        state.exit_streak += 1
        if state.exit_streak >= self.config.exit_frames:
            event = self._build_transition(
                state,
                action=EventAction.CANCELLED,
                direction=CrossingDirection.UNKNOWN,
                new_state=ViolationState.CANCELLED,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
            self._end_active_event(state, ViolationState.CANCELLED)
            return [event]
        return []

    def _start_event(
        self,
        state: _TrackState,
        track: TrackedDetection,
        *,
        roi_evaluation: RoiEvaluation,
        door_line_evaluation: DoorLineEvaluation | None,
        frame_index: int,
        video_time_ms: float,
        direction: CrossingDirection = CrossingDirection.INBOUND,
    ) -> ViolationEvent:
        event_key = (
            f"{self.event_namespace}:{track.track_id}:{state.event_seq}"
        )
        state.active_event = _ActiveEvent(
            event_key=event_key,
            first_frame_index=frame_index,
            first_video_time_ms=video_time_ms,
        )
        state.state = ViolationState.INSIDE
        state.hit_streak = 1
        state.exit_streak = 0
        return ViolationEvent(
            event_key=event_key,
            track_id=track.track_id,
            class_id=track.class_id,
            class_name=track.class_name,
            confidence=track.confidence,
            bbox=track.bbox,
            roi_evaluation=roi_evaluation,
            door_line_evaluation=door_line_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
            event_seq=state.event_seq,
            action=EventAction.STARTED,
            direction=direction,
            state=ViolationState.INSIDE,
        )

    def _confirm_event(
        self,
        state: _TrackState,
        track: TrackedDetection,
        *,
        roi_evaluation: RoiEvaluation,
        door_line_evaluation: DoorLineEvaluation | None,
        frame_index: int,
        video_time_ms: float,
    ) -> ViolationEvent:
        state.state = ViolationState.ALARM
        state.exit_streak = 0
        state.effective_streak = 0
        state.is_effective = False
        self._confirmed_class_names.add(track.class_name)
        return ViolationEvent(
            event_key=self._active_key(state),
            track_id=track.track_id,
            class_id=track.class_id,
            class_name=track.class_name,
            confidence=track.confidence,
            bbox=track.bbox,
            roi_evaluation=roi_evaluation,
            door_line_evaluation=door_line_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
            event_seq=state.event_seq,
            action=EventAction.CONFIRMED,
            direction=self._active_direction(state),
            state=ViolationState.ALARM,
        )

    def _build_transition(
        self,
        track_state: _TrackState,
        *,
        action: EventAction,
        direction: CrossingDirection,
        new_state: ViolationState,
        frame_index: int,
        video_time_ms: float,
    ) -> ViolationEvent:
        if track_state.last_bbox is None:
            raise RuntimeError("活动事件缺少最近检测框")
        return ViolationEvent(
            event_key=self._active_key(track_state),
            track_id=self._track_id_for(track_state),
            class_id=track_state.last_class_id,
            class_name=track_state.last_class_name,
            confidence=track_state.last_confidence,
            bbox=track_state.last_bbox,
            roi_evaluation=track_state.last_roi_evaluation,
            door_line_evaluation=track_state.last_door_line_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
            event_seq=track_state.event_seq,
            action=action,
            direction=direction,
            state=new_state,
            status_reason=track_state.status_reason,
        )

    def _advance_missing_states(
        self,
        seen_track_ids: set[int],
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> list[ViolationEvent]:
        events: list[ViolationEvent] = []
        for track_id, state in self._states.items():
            if track_id in seen_track_ids or state.active_event is None:
                continue
            state.lost_frames += 1
            if state.lost_frames < self.config.lost_grace_frames:
                continue
            confirmed = state.state in {ViolationState.ALARM, ViolationState.EFFECTIVE, ViolationState.LEAVING}
            if confirmed and state.is_effective:
                action = EventAction.CLOSED
                terminal_state = ViolationState.CLOSED
            elif confirmed:
                action = EventAction.REVOKED
                terminal_state = ViolationState.REVOKED
            else:
                action = EventAction.CANCELLED
                terminal_state = ViolationState.CANCELLED
            events.append(
                self._build_transition(
                    state,
                    action=action,
                    direction=CrossingDirection.UNKNOWN,
                    new_state=terminal_state,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
            )
            self._end_active_event(state, terminal_state)
            state.armed = False
        return events

    def _active_key(self, state: _TrackState) -> str:
        if state.active_event is None:
            raise RuntimeError("当前轨迹没有活动事件")
        return state.active_event.event_key

    def _active_direction(self, state: _TrackState) -> CrossingDirection:
        if state.last_door_line_evaluation is None:
            return CrossingDirection.UNKNOWN
        return CrossingDirection.INBOUND

    def _track_id_for(self, state: _TrackState) -> int:
        for track_id, candidate in self._states.items():
            if candidate is state:
                return track_id
        raise RuntimeError("当前轨迹状态未注册")

    @staticmethod
    def _end_active_event(
        state: _TrackState,
        terminal_state: ViolationState,
    ) -> None:
        state.active_event = None
        state.state = terminal_state
        state.hit_streak = 0
        state.effective_streak = 0
        state.exit_streak = 0
        state.lost_frames = 0
        state.is_effective = False
        state.event_seq += 1
        state.status_reason = ""
