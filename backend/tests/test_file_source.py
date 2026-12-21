from pathlib import Path

import cv2
import numpy as np

from app.video.file_source import FileVideoSource


def create_video(path: Path, frame_count: int = 4) -> None:
    writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"MJPG"),
        10.0,
        (32, 32),
    )
    assert writer.isOpened()
    try:
        for index in range(frame_count):
            frame = np.full((32, 32, 3), index * 30, dtype=np.uint8)
            writer.write(frame)
    finally:
        writer.release()


def test_file_video_source_reads_ordered_frames(tmp_path: Path) -> None:
    video_path = tmp_path / "sample.avi"
    create_video(video_path)

    with FileVideoSource(video_path) as source:
        metadata = source.metadata
        packets = []
        while True:
            packet = source.read()
            if packet is None:
                break
            packets.append(packet)

    assert metadata.width == 32
    assert metadata.height == 32
    assert metadata.fps == 10.0
    assert len(packets) == 4
    assert [packet.frame_index for packet in packets] == [0, 1, 2, 3]
    assert all(packet.video_time_ms >= 0 for packet in packets)

