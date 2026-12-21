from dataclasses import dataclass, field
from enum import Enum

from app.ai.roi import RoiEvaluation, RoiRegion
from app.ai.tracking import TrackedDetection
from app.ai.types import BoundingBox


class ViolationState(str, Enum):
    NORMAL = "NORMAL"
    DETECTED = "DETECTED"
    PENDING = "PENDING"
    ALARM = "ALARM"
    RESET = "RESET"


@dataclass(frozen=True, slots=True)
class ViolationRuleConfig:
    candidate_class_names: frozenset[str] = field(
        default_factory=lambda: frozenset({"bicycle", "motorcycle"})
    )
    entry_frames: int = 5
    exit_frames: int = 10
    lost_grace_frames: int = 5
    alarm_cooldown_ms: int = 5_000
    min_alarm_confidence: float = 0.35

    def __post_init__(self) -> None:
        if not self.candidate_class_names:
            raise ValueError("candidate_class_names 不能为空")
        if self.entry_frames < 1:
            raise ValueError("entry_frames 必须大于 0")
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
    roi_evaluation: RoiEvaluation
    frame_index: int
    video_time_ms: float
    event_seq: int


@dataclass(slots=True)
class _TrackState:
    state: ViolationState = ViolationState.NORMAL
    hit_streak: int = 0
    exit_streak: int = 0
    lost_frames: int = 0
    event_seq: int = 0
    last_class_id: int = -1
    last_class_name: str = ""
    last_confidence: float = 0.0
    last_bbox: BoundingBox | None = None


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
        self._last_alarm_time_by_class: dict[str, float] = {}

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
            state.lost_frames = 0
            state.last_class_id = track.class_id
            state.last_class_name = track.class_name
            state.last_confidence = track.confidence
            state.last_bbox = track.bbox

            if state.state == ViolationState.RESET:
                state.state = ViolationState.NORMAL

            roi_evaluation = self.roi.evaluate(
                track.bbox,
                frame_width,
                frame_height,
            )
            event = self._advance(
                state,
                track,
                roi_evaluation,
                frame_index=frame_index,
                video_time_ms=video_time_ms,
            )
            if event is not None:
                events.append(event)

        self._advance_missing_states(seen_track_ids)
        return events

    def state_for(self, track_id: int) -> ViolationState | None:
        state = self._states.get(track_id)
        return state.state if state is not None else None

    def reset(self) -> None:
        self._states.clear()
        self._last_alarm_time_by_class.clear()

    def _advance(
        self,
        state: _TrackState,
        track: TrackedDetection,
        roi_evaluation: RoiEvaluation,
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> ViolationEvent | None:
        qualified_hit = (
            roi_evaluation.is_hit
            and track.confidence >= self.config.min_alarm_confidence
        )

        if state.state == ViolationState.ALARM:
            if qualified_hit:
                state.exit_streak = 0
            else:
                state.exit_streak += 1
                if state.exit_streak >= self.config.exit_frames:
                    self._close_event(state)
            return None

        if not qualified_hit:
            state.hit_streak = 0
            state.exit_streak += 1
            if state.state == ViolationState.PENDING:
                state.state = ViolationState.DETECTED
            elif state.state == ViolationState.NORMAL:
                state.state = ViolationState.DETECTED
            return None

        state.exit_streak = 0
        if state.state in {
            ViolationState.NORMAL,
            ViolationState.DETECTED,
        }:
            state.state = ViolationState.PENDING
            state.hit_streak = 1
            if state.hit_streak >= self.config.entry_frames:
                return self._build_event(
                    state,
                    track,
                    roi_evaluation,
                    frame_index=frame_index,
                    video_time_ms=video_time_ms,
                )
            return None

        if state.state != ViolationState.PENDING:
            return None

        state.hit_streak += 1
        if state.hit_streak < self.config.entry_frames:
            return None

        return self._build_event(
            state,
            track,
            roi_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
        )

    def _build_event(
        self,
        state: _TrackState,
        track: TrackedDetection,
        roi_evaluation: RoiEvaluation,
        *,
        frame_index: int,
        video_time_ms: float,
    ) -> ViolationEvent | None:
        state.state = ViolationState.ALARM
        last_alarm_time = self._last_alarm_time_by_class.get(
            track.class_name
        )
        if (
            last_alarm_time is not None
            and video_time_ms - last_alarm_time
            < self.config.alarm_cooldown_ms
        ):
            return None
        self._last_alarm_time_by_class[track.class_name] = video_time_ms
        return ViolationEvent(
            event_key=(
                f"{self.event_namespace}:{track.track_id}:"
                f"{state.event_seq}"
            ),
            track_id=track.track_id,
            class_id=track.class_id,
            class_name=track.class_name,
            confidence=track.confidence,
            bbox=track.bbox,
            roi_evaluation=roi_evaluation,
            frame_index=frame_index,
            video_time_ms=video_time_ms,
            event_seq=state.event_seq,
        )

    def _advance_missing_states(self, seen_track_ids: set[int]) -> None:
        for track_id, state in self._states.items():
            if track_id in seen_track_ids:
                continue
            if state.state in {ViolationState.NORMAL, ViolationState.RESET}:
                if state.state == ViolationState.RESET:
                    state.state = ViolationState.NORMAL
                continue

            state.lost_frames += 1
            if state.lost_frames < self.config.lost_grace_frames:
                continue

            self._close_event(state)

    def _close_event(self, state: _TrackState) -> None:
        was_alarm = state.state == ViolationState.ALARM
        state.state = ViolationState.RESET
        state.hit_streak = 0
        state.exit_streak = 0
        state.lost_frames = 0
        if was_alarm:
            state.event_seq += 1

