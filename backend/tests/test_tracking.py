import numpy as np

from app.ai.tracking import ByteTrackAdapter, ClassAwareByteTrackAdapter
from app.ai.types import BoundingBox, Detection


class FakeTracker:
    def __init__(self) -> None:
        self.updated = False

    def update(self, batch, frame=None):
        self.updated = True
        assert batch.xywh.shape == (1, 4)
        return np.asarray(
            [[10, 20, 80, 120, 7, 0.9, 1, 0]],
            dtype=np.float32,
        )

    def reset(self) -> None:
        self.updated = False


class FakeLostTrack:
    track_id = 9
    cls = 1
    score = 0.35
    xyxy = np.asarray([15.0, 25.0, 75.0, 115.0], dtype=np.float32)


class FakeTrackerWithLost(FakeTracker):
    lost_stracks = [FakeLostTrack()]


class ClassEchoTracker:
    def update(self, batch, frame=None):
        rows = []
        for index, (confidence, class_id, xywh) in enumerate(
            zip(batch.conf, batch.cls, batch.xywh)
        ):
            center_x, center_y, width, height = xywh
            rows.append(
                [
                    center_x - width / 2,
                    center_y - height / 2,
                    center_x + width / 2,
                    center_y + height / 2,
                    int(class_id) + 10,
                    confidence,
                    class_id,
                    index,
                ]
            )
        return np.asarray(rows, dtype=np.float32)

    def reset(self):
        pass


def test_bytetrack_adapter_normalizes_tracker_output() -> None:
    fake_tracker = FakeTracker()
    adapter = ByteTrackAdapter(
        tracker_factory=lambda config: fake_tracker,
    )
    detection = Detection(
        class_id=1,
        class_name="motorcycle",
        confidence=0.9,
        bbox=BoundingBox(10, 20, 80, 120),
    )

    tracks = adapter.update([detection])

    assert fake_tracker.updated is True
    assert len(tracks) == 1
    assert tracks[0].track_id == 7
    assert tracks[0].class_name == "motorcycle"
    assert tracks[0].bbox.x2 == 80


def test_bytetrack_adapter_exposes_lost_tracks_for_display() -> None:
    adapter = ByteTrackAdapter(
        tracker_factory=lambda config: FakeTrackerWithLost(),
    )
    detection = Detection(
        class_id=1,
        class_name="motorcycle",
        confidence=0.9,
        bbox=BoundingBox(10, 20, 80, 120),
    )

    active = adapter.update([detection])
    display = adapter.display_tracks()

    assert [track.track_id for track in active] == [7]
    assert {track.track_id for track in display} == {7, 9}
    lost = next(track for track in display if track.track_id == 9)
    assert lost.is_lost is True
    assert lost.class_name == "motorcycle"


def test_class_aware_tracker_keeps_vehicle_and_person_ids_separate() -> None:
    adapter = ClassAwareByteTrackAdapter(
        tracker_factory=lambda config: ClassEchoTracker(),
    )
    vehicle = Detection(
        class_id=1,
        class_name="motorcycle",
        confidence=0.9,
        bbox=BoundingBox(10, 20, 80, 120),
    )
    person = Detection(
        class_id=2,
        class_name="person",
        confidence=0.8,
        bbox=BoundingBox(30, 40, 70, 140),
    )

    tracks = adapter.update([vehicle, person])

    assert {track.class_name for track in tracks} == {"motorcycle", "person"}
    ids_by_class = {track.class_name: track.track_id for track in tracks}
    assert ids_by_class["motorcycle"] == 11
    assert ids_by_class["person"] == 1_000_012

