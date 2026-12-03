import time
from typing import Protocol


class Clock(Protocol):
    def now_ms(self) -> int: ...


class SystemClock(Clock):
    """Wall-clock time (UTC ms). Use MonotonicClock for live game deadlines."""

    def now_ms(self) -> int:
        return int(time.time() * 1000)


class MonotonicClock(Clock):
    """Monotonic time in ms; immune to system clock adjustments. For live deadlines."""

    def now_ms(self) -> int:
        return int(time.monotonic() * 1000)


class ManualClock(Clock):
    def __init__(self, start_ms: int = 0) -> None:
        self._current_ms = start_ms

    def now_ms(self) -> int:
        return self._current_ms

    def advance(self, ms: int) -> None:
        if ms < 0:
            raise ValueError("Cannot advance clock by a negative amount")
        self._current_ms += ms
