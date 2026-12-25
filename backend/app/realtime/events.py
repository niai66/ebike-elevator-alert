import asyncio
from dataclasses import dataclass
from threading import Lock
from typing import Any
import uuid


@dataclass(frozen=True, slots=True)
class EventSubscriber:
    queue: asyncio.Queue
    loop: asyncio.AbstractEventLoop


class WebSocketEventBus:
    def __init__(self) -> None:
        self._lock = Lock()
        self._subscribers: dict[int, dict[str, EventSubscriber]] = {}

    def subscribe(
        self,
        task_id: int,
        *,
        queue_size: int = 100,
    ) -> tuple[str, asyncio.Queue]:
        subscriber_id = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        subscriber = EventSubscriber(
            queue=asyncio.Queue(maxsize=queue_size),
            loop=loop,
        )
        with self._lock:
            self._subscribers.setdefault(task_id, {})[
                subscriber_id
            ] = subscriber
        return subscriber_id, subscriber.queue

    def unsubscribe(self, task_id: int, subscriber_id: str) -> None:
        with self._lock:
            task_subscribers = self._subscribers.get(task_id)
            if not task_subscribers:
                return
            task_subscribers.pop(subscriber_id, None)
            if not task_subscribers:
                self._subscribers.pop(task_id, None)

    def publish(self, task_id: int, message: dict[str, Any]) -> int:
        with self._lock:
            subscribers = list(
                self._subscribers.get(task_id, {}).values()
            )
        delivered = 0
        for subscriber in subscribers:
            try:
                subscriber.loop.call_soon_threadsafe(
                    self._put_latest,
                    subscriber.queue,
                    message,
                )
                delivered += 1
            except RuntimeError:
                continue
        return delivered

    @staticmethod
    def _put_latest(queue: asyncio.Queue, message: dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass

