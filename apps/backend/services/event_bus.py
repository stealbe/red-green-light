import asyncio
import time
from collections.abc import Callable
from typing import Any

from rlgl_core.contracts.websocket import event_adapter


def unix_ms() -> int:
    return int(time.time() * 1000)


class Subscriber:
    """Bounded per-client queue. A full queue disconnects the client (it resyncs by reconnecting)."""

    def __init__(self, maxsize: int) -> None:
        self.queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize)
        self.overflowed = False


class EventBus:
    """Single ordered sequence of authoritative events (websocket.md).

    ``publish`` is synchronous and never blocks: game progress must not depend on a slow
    browser. Because there is no ``await`` between assigning a sequence and fan-out, a
    subscriber registered together with a snapshot capture sees exactly the later events.
    """

    def __init__(self, *, queue_size: int = 256, time_ms: Callable[[], int] = unix_ms) -> None:
        self._queue_size = queue_size
        self._time_ms = time_ms
        self._sequence = 0
        self._subscribers: set[Subscriber] = set()

    @property
    def last_sequence(self) -> int:
        return self._sequence

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def now_ms(self) -> int:
        return self._time_ms()

    def subscribe(self) -> Subscriber:
        subscriber = Subscriber(self._queue_size)
        self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber: Subscriber) -> None:
        self._subscribers.discard(subscriber)

    def build(
        self,
        type_: str,
        data: Any,
        *,
        sequence: int,
        session_id: str | None = None,
        session_time_ms: int | None = None,
    ) -> dict[str, Any]:
        """Validate against the wire contract and return the JSON-ready envelope."""
        event = event_adapter.validate_python(
            {
                "type": type_,
                "sequence": sequence,
                "session_id": session_id,
                "timestamp_ms": self._time_ms(),
                "session_time_ms": session_time_ms,
                "data": data,
            }
        )
        return event.model_dump(mode="json", by_alias=True)

    def publish(
        self,
        type_: str,
        data: Any = None,
        *,
        make_data: Callable[[int], Any] | None = None,
        session_id: str | None = None,
        session_time_ms: int | None = None,
    ) -> dict[str, Any]:
        """Assign the next sequence and fan out. ``make_data(seq)`` builds sequence-bound data."""
        sequence = self._sequence + 1
        payload = make_data(sequence) if make_data is not None else data
        wire = self.build(
            type_,
            payload,
            sequence=sequence,
            session_id=session_id,
            session_time_ms=session_time_ms,
        )
        self._sequence = sequence  # only advance after the event validated
        for subscriber in tuple(self._subscribers):
            if subscriber.overflowed:
                continue
            try:
                subscriber.queue.put_nowait(wire)
            except asyncio.QueueFull:
                subscriber.overflowed = True
                while not subscriber.queue.empty():
                    subscriber.queue.get_nowait()
                subscriber.queue.put_nowait(None)  # wake the consumer: disconnect and resync
        return wire
