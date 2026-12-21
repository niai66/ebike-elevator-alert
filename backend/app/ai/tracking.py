from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np

from app.ai.types import BoundingBox, Detection
from app.core.runtime import configure_ml_runtime


class TrackerError(RuntimeError):
    """Raised when ByteTrack cannot be created or updated."""


@dataclass(frozen=True, slots=True)
class ByteTrackConfig:
    track_high_threshold: float = 0.25
    track_low_threshold: float = 0.10
    new_track_threshold: float = 0.25
    track_buffer: int = 30
    match_threshold: float = 0.80
    fuse_score: bool = True

    def __post_init__(self) -> None:
        if not 0.0 <= self.track_low_threshold < self.track_high_threshold <= 1.0:
            raise ValueError("ByteTrack 置信度阈值必须满足 0 <= low < high <= 1")
        if not 0.0 <= self.new_track_threshold <= 1.0:
            raise ValueError("new_track_threshold 必须位于 0 到 1 之间")
        if not 0.0 <= self.match_threshold <= 1.0:
            raise ValueError("match_threshold 必须位于 0 到 1 之间")
        if self.track_buffer < 1:
            raise ValueError("track_buffer 必须大于 0")


@dataclass(frozen=True, slots=True)
class TrackedDetection:
    track_id: int
    class_id: int
    class_name: str
    confidence: float
    bbox: BoundingBox
    is_lost: bool = False


@dataclass(frozen=True, slots=True)
class DetectionBatch:
    """Numpy-backed detection batch accepted by Ultralytics BYTETracker."""

    conf: np.ndarray
    cls: np.ndarray
    xywh: np.ndarray

    def __len__(self) -> int:
        return int(len(self.conf))

    def __getitem__(self, index: Any) -> "DetectionBatch":
        return DetectionBatch(
            conf=self.conf[index],
            cls=self.cls[index],
            xywh=self.xywh[index],
        )

    @classmethod
    def from_detections(
        cls,
        detections: list[Detection],
    ) -> "DetectionBatch":
        conf = np.asarray(
            [detection.confidence for detection in detections],
            dtype=np.float32,
        )
        class_ids = np.asarray(
            [detection.class_id for detection in detections],
            dtype=np.float32,
        )
        xywh = np.asarray(
            [
                [
                    (detection.bbox.x1 + detection.bbox.x2) / 2.0,
                    (detection.bbox.y1 + detection.bbox.y2) / 2.0,
                    detection.bbox.width,
                    detection.bbox.height,
                ]
                for detection in detections
            ],
            dtype=np.float32,
        ).reshape((-1, 4))
        return cls(conf=conf, cls=class_ids, xywh=xywh)


def _create_bytetracker(config: ByteTrackConfig) -> Any:
    configure_ml_runtime()
    from ultralytics.trackers.byte_tracker import BYTETracker

    args = SimpleNamespace(
        tracker_type="bytetrack",
        track_high_thresh=config.track_high_threshold,
        track_low_thresh=config.track_low_threshold,
        new_track_thresh=config.new_track_threshold,
        track_buffer=config.track_buffer,
        match_thresh=config.match_threshold,
        fuse_score=config.fuse_score,
    )
    return BYTETracker(args)


class ByteTrackAdapter:
    def __init__(
        self,
        config: ByteTrackConfig | None = None,
        *,
        tracker_factory: Callable[[ByteTrackConfig], Any] | None = None,
        track_id_offset: int = 0,
    ) -> None:
        if track_id_offset < 0:
            raise ValueError("track_id_offset 不能小于 0")
        self.config = config or ByteTrackConfig()
        self.track_id_offset = track_id_offset
        factory = tracker_factory or _create_bytetracker
        try:
            self._tracker = factory(self.config)
        except Exception as exc:
            raise TrackerError(f"ByteTrack 初始化失败: {exc}") from exc
        self._active_tracks: list[TrackedDetection] = []
        self._class_names_by_id: dict[int, str] = {}

    def update(
        self,
        detections: list[Detection],
        *,
        frame: np.ndarray | None = None,
    ) -> list[TrackedDetection]:
        batch = DetectionBatch.from_detections(detections)
        try:
            raw_tracks = self._tracker.update(batch, frame)
        except Exception as exc:
            raise TrackerError(f"ByteTrack 更新失败: {exc}") from exc

        tracked: list[TrackedDetection] = []
        array = np.asarray(raw_tracks)
        if array.size:
            if array.ndim != 2 or array.shape[1] < 8:
                raise TrackerError(
                    f"ByteTrack 返回格式异常: shape={array.shape}"
                )

            for row in array:
                detection_index = int(row[7])
                if detection_index < 0 or detection_index >= len(detections):
                    raise TrackerError(
                        f"ByteTrack 返回了无效检测索引: {detection_index}"
                    )
                detection = detections[detection_index]
                tracked.append(
                    TrackedDetection(
                        track_id=int(row[4]) + self.track_id_offset,
                        class_id=int(row[6]),
                        class_name=detection.class_name,
                        confidence=float(row[5]),
                        bbox=BoundingBox(
                            x1=float(row[0]),
                            y1=float(row[1]),
                            x2=float(row[2]),
                            y2=float(row[3]),
                        ),
                    )
                )
                self._class_names_by_id[int(row[6])] = detection.class_name

        self._active_tracks = tracked
        return tracked

    def display_tracks(self) -> list[TrackedDetection]:
        """Return active and short-term lost tracks for visualization only."""
        display_by_id = {
            track.track_id: track for track in self._active_tracks
        }
        lost_stracks = getattr(self._tracker, "lost_stracks", [])
        for track in lost_stracks:
            track_id = int(track.track_id) + self.track_id_offset
            if track_id in display_by_id:
                continue
            class_id = int(track.cls)
            display_by_id[track_id] = TrackedDetection(
                track_id=track_id,
                class_id=class_id,
                class_name=self._class_names_by_id.get(
                    class_id,
                    str(class_id),
                ),
                confidence=float(track.score),
                bbox=BoundingBox(
                    x1=float(track.xyxy[0]),
                    y1=float(track.xyxy[1]),
                    x2=float(track.xyxy[2]),
                    y2=float(track.xyxy[3]),
                ),
                is_lost=True,
            )
        return list(display_by_id.values())

    def reset(self) -> None:
        self._active_tracks = []
        self._class_names_by_id.clear()
        if hasattr(self._tracker, "reset"):
            self._tracker.reset()
        elif hasattr(self._tracker, "reset_id"):
            self._tracker.reset_id()

    def close(self) -> None:
        self.reset()


class ClassAwareByteTrackAdapter:
    """Run separate ByteTrack instances for vehicles and people."""

    VEHICLE_CLASSES = frozenset({"bicycle", "motorcycle"})
    PERSON_CLASSES = frozenset({"person"})
    PERSON_TRACK_OFFSET = 1_000_000

    def __init__(
        self,
        config: ByteTrackConfig | None = None,
        *,
        tracker_factory: Callable[[ByteTrackConfig], Any] | None = None,
    ) -> None:
        tracker_config = config or ByteTrackConfig()
        self._vehicle_tracker = ByteTrackAdapter(
            tracker_config,
            tracker_factory=tracker_factory,
            track_id_offset=0,
        )
        self._person_tracker = ByteTrackAdapter(
            tracker_config,
            tracker_factory=tracker_factory,
            track_id_offset=self.PERSON_TRACK_OFFSET,
        )

    def update(
        self,
        detections: list[Detection],
        *,
        frame: np.ndarray | None = None,
    ) -> list[TrackedDetection]:
        vehicle_detections = [
            detection
            for detection in detections
            if detection.class_name in self.VEHICLE_CLASSES
        ]
        person_detections = [
            detection
            for detection in detections
            if detection.class_name in self.PERSON_CLASSES
        ]
        vehicles = self._vehicle_tracker.update(
            vehicle_detections,
            frame=frame,
        )
        people = self._person_tracker.update(
            person_detections,
            frame=frame,
        )
        return [*vehicles, *people]

    def display_tracks(self) -> list[TrackedDetection]:
        return [
            *self._vehicle_tracker.display_tracks(),
            *(
                track
                for track in self._person_tracker.display_tracks()
                if not track.is_lost
            ),
        ]

    def reset(self) -> None:
        self._vehicle_tracker.reset()
        self._person_tracker.reset()

    def close(self) -> None:
        self._vehicle_tracker.close()
        self._person_tracker.close()

