from abc import ABC, abstractmethod

from app.video.types import FramePacket, VideoMetadata


class VideoSourceError(RuntimeError):
    """Raised when a video source cannot be opened or read."""


class VideoSource(ABC):
    @abstractmethod
    def open(self) -> None:
        """Open the source and make metadata available."""

    @abstractmethod
    def read(self) -> FramePacket | None:
        """Read the next frame, or return None when the source ends."""

    @abstractmethod
    def release(self) -> None:
        """Release source resources."""

    @property
    @abstractmethod
    def metadata(self) -> VideoMetadata:
        """Return metadata after the source has been opened."""

    def __enter__(self) -> "VideoSource":
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.release()

