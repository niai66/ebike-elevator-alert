from dataclasses import dataclass
import secrets
from threading import Lock
import time


@dataclass(frozen=True, slots=True)
class StreamTicket:
    task_id: int
    user_id: int
    expires_at: float


class StreamTicketStore:
    def __init__(self, *, expire_seconds: int) -> None:
        self.expire_seconds = expire_seconds
        self._lock = Lock()
        self._tickets: dict[str, StreamTicket] = {}

    def issue(self, *, task_id: int, user_id: int) -> tuple[str, int]:
        token = secrets.token_urlsafe(32)
        ticket = StreamTicket(
            task_id=task_id,
            user_id=user_id,
            expires_at=time.monotonic() + self.expire_seconds,
        )
        with self._lock:
            self._remove_expired()
            self._tickets[token] = ticket
        return token, self.expire_seconds

    def validate(self, token: str, *, task_id: int) -> bool:
        with self._lock:
            self._remove_expired()
            ticket = self._tickets.get(token)
            return ticket is not None and ticket.task_id == task_id

    def _remove_expired(self) -> None:
        now = time.monotonic()
        expired = [
            token
            for token, ticket in self._tickets.items()
            if ticket.expires_at <= now
        ]
        for token in expired:
            self._tickets.pop(token, None)

