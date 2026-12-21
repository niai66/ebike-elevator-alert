from dataclasses import dataclass
from threading import Condition, Lock
import time


@dataclass(frozen=True, slots=True)
class FrameSnapshot:
    version: int
    jpeg_bytes: bytes


class LatestFrameBuffer:
    def __init__(self) -> None:
        self._condition = Condition()
        self._jpeg_bytes: bytes | None = None
        self._version = 0
        self._closed = False

    def publish_jpeg(self, jpeg_bytes: bytes) -> None:
        if not jpeg_bytes:
            return
        with self._condition:
            if self._closed:
                return
            self._jpeg_bytes = jpeg_bytes
            self._version += 1
            self._condition.notify_all()

    def latest(self) -> FrameSnapshot | None:
        with self._condition:
            if self._jpeg_bytes is None:
                return None
            return FrameSnapshot(
                version=self._version,
                jpeg_bytes=self._jpeg_bytes,
            )

    def wait_next(
        self,
        last_version: int,
        *,
        timeout: float,
    ) -> FrameSnapshot | None:
        deadline = time.monotonic() + timeout
        with self._condition:
            while not self._closed and self._version <= last_version:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._condition.wait(timeout=remaining)

            if self._jpeg_bytes is None or self._version <= last_version:
                return None
            return FrameSnapshot(
                version=self._version,
                jpeg_bytes=self._jpeg_bytes,
            )

    @property
    def closed(self) -> bool:
        with self._condition:
            return self._closed

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()


class FrameRegistry:
    def __init__(self) -> None:
        self._lock = Lock()
        self._buffers: dict[int, LatestFrameBuffer] = {}

    def get_or_create(self, task_id: int) -> LatestFrameBuffer:
        with self._lock:
            buffer = self._buffers.get(task_id)
            if buffer is None:
                buffer = LatestFrameBuffer()
                self._buffers[task_id] = buffer
            return buffer

    def get(self, task_id: int) -> LatestFrameBuffer | None:
        with self._lock:
            return self._buffers.get(task_id)

    def remove(self, task_id: int) -> None:
        with self._lock:
            buffer = self._buffers.pop(task_id, None)
        if buffer is not None:
            buffer.close()

    def close_all(self) -> None:
        with self._lock:
            buffers = list(self._buffers.values())
            self._buffers.clear()
        for buffer in buffers:
            buffer.close()

