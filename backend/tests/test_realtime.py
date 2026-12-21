import asyncio

import pytest

from app.realtime.events import WebSocketEventBus
from app.realtime.frames import FrameRegistry
from app.realtime.tickets import StreamTicketStore


def test_latest_frame_buffer_wakes_waiter() -> None:
    registry = FrameRegistry()
    buffer = registry.get_or_create(10)

    buffer.publish_jpeg(b"jpeg-frame")
    snapshot = buffer.wait_next(-1, timeout=0.1)

    assert snapshot is not None
    assert snapshot.version == 1
    assert snapshot.jpeg_bytes == b"jpeg-frame"

    registry.remove(10)
    assert buffer.closed is True
    assert buffer.wait_next(snapshot.version, timeout=0.1) is None


def test_stream_ticket_is_bound_to_task() -> None:
    store = StreamTicketStore(expire_seconds=10)

    token, expires_in = store.issue(task_id=7, user_id=1)

    assert expires_in == 10
    assert store.validate(token, task_id=7) is True
    assert store.validate(token, task_id=8) is False
    assert store.validate("invalid", task_id=7) is False


def test_websocket_event_bus_delivers_message() -> None:
    async def scenario() -> dict:
        bus = WebSocketEventBus()
        subscriber_id, queue = bus.subscribe(1)
        try:
            bus.publish(1, {"type": "task_status", "data": {"status": "running"}})
            return await asyncio.wait_for(queue.get(), timeout=1.0)
        finally:
            bus.unsubscribe(1, subscriber_id)

    message = asyncio.run(scenario())

    assert message["type"] == "task_status"
    assert message["data"]["status"] == "running"

