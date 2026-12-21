import asyncio
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi import UploadFile
from starlette.datastructures import Headers

from app.core.config import Settings
from app.services.file_storage import FileStorageError, FileStorageService


def make_video_bytes(path: Path) -> bytes:
    writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"MJPG"),
        10.0,
        (64, 64),
    )
    assert writer.isOpened()
    try:
        for index in range(5):
            frame = np.full((64, 64, 3), index * 40, dtype=np.uint8)
            writer.write(frame)
    finally:
        writer.release()
    return path.read_bytes()


def test_upload_video_is_stored_with_metadata(tmp_path: Path) -> None:
    video_bytes = make_video_bytes(tmp_path / "source.avi")
    upload = UploadFile(
        file=BytesIO(video_bytes),
        filename="source.avi",
        headers=Headers({"content-type": "video/x-msvideo"}),
    )
    storage = FileStorageService(
        Settings(environment="testing", max_upload_size_mb=1)
    )

    stored = asyncio.run(storage.save_video_upload(upload))
    try:
        assert stored.relative_path.startswith("uploads/videos/")
        assert stored.width == 64
        assert stored.height == 64
        assert stored.file_size == len(video_bytes)
        assert len(stored.checksum_sha256) == 64
        assert storage.resolve_video_path(stored.relative_path).is_file()
    finally:
        storage.delete_relative_file(stored.relative_path)


def test_storage_rejects_path_outside_upload_directory() -> None:
    storage = FileStorageService(Settings(environment="testing"))

    with pytest.raises(FileStorageError):
        storage.resolve_video_path("../.env")

