import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.api.deps import get_stream_ticket_store
from app.core.exceptions import AppError
from app.realtime.frames import LatestFrameBuffer
from app.realtime.tickets import StreamTicketStore


router = APIRouter(prefix="/video", tags=["Video Stream"])


@router.get("/stream/{task_id}")
def stream_task_video(
    task_id: int,
    request: Request,
    ticket: Annotated[str, Query(min_length=20)],
    ticket_store: Annotated[
        StreamTicketStore,
        Depends(get_stream_ticket_store),
    ],
) -> StreamingResponse:
    if not ticket_store.validate(ticket, task_id=task_id):
        raise AppError("视频流 ticket 无效或已过期", status_code=403)

    buffer: LatestFrameBuffer = request.app.state.frame_registry.get_or_create(
        task_id
    )

    async def generate():
        last_version = -1
        while True:
            if await request.is_disconnected():
                return
            if buffer.closed:
                return

            snapshot = await asyncio.to_thread(
                buffer.wait_next,
                last_version,
                timeout=2.0,
            )
            if snapshot is None:
                await asyncio.sleep(0.02)
                continue
            last_version = snapshot.version
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n"
                + f"Content-Length: {len(snapshot.jpeg_bytes)}\r\n\r\n".encode(
                    "ascii"
                )
                + snapshot.jpeg_bytes
                + b"\r\n"
            )

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
        },
    )

