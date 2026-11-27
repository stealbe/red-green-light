from typing import Protocol

class Clock(Protocol):
    def now_ms(self) -> int:...
    
class SystemClock(Clock):
    def now_ms(self) -> int:
        import time
        return int(time.time() * 1000)
    
class ManualClock(Clock):
    def __init__(self, start_ms: int = 0) -> None:
        self._current_ms = start_ms

    def now_ms(self) -> int:
        return self._current_ms

    def advance(self, ms: int) -> None:
        if ms < 0:
            raise ValueError("Cannot advance clock by a negative amount")
        self._current_ms += ms