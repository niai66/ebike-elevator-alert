from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    width: int
    height: int
    fps: float
    total_frames: int
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class FramePacket:
    frame: np.ndarray
    frame_index: int
    video_time_ms: float

