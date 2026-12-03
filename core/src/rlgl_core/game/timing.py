from random import Random, randint


class Timing:
    def __init__(self, seed: int | None = None) -> None:
        self._seed = seed if seed is not None else randint(0, 2**32 - 1)
        self._random = Random(self._seed)

    def get_seed(self) -> int:
        return self._seed

    def set_seed(self, seed: int) -> None:
        self._seed = seed
        self._random = Random(self._seed)

    def get_random_duration(self, min_ms: int, max_ms: int) -> int:
        if min_ms < 0 or max_ms < 0:
            raise ValueError("min_ms and max_ms must be non-negative")
        if min_ms > max_ms:
            raise ValueError("min_ms must be less than or equal to max_ms")
        return self._random.randint(min_ms, max_ms)

    @staticmethod
    def get_deadline(start_time: int, duration_ms: int) -> int:
        if duration_ms < 0:
            raise ValueError("duration_ms must be non-negative")
        return start_time + duration_ms

    @staticmethod
    def is_expired(current_time: int, deadline: int) -> bool:
        return current_time >= deadline
