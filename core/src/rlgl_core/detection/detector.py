"""Explainable motion detector: a port of ``apps/web/src/csi/detector.ts``.

Score = mean per-subcarrier amplitude variance over a short window / the empty-room variance.
An empty room scores about 1; the band between ``T_STILL`` and ``T_MOVE`` is "unknown" on purpose
(neither clearly moving nor clearly still: do not guess).

Behaviour is kept identical to the TypeScript original; ``tests/test_detection_parity.py`` and
``apps/web/src/csi/detector.parity.test.ts`` check both against the same fixture
(``simulation/golden/detector-parity.json``). Differences: float64 here, float32 there.
"""

from collections import deque
from dataclasses import dataclass
from enum import StrEnum

N_SUB = 52
WINDOW = 40
DECISION_EVERY = 10
T_STILL = 5.0
T_MOVE = 20.0
NOISE_FLOOR_MIN = 1e-12


class DetectorState(StrEnum):
    STILL = "still"
    MOVE = "move"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Baseline:
    mean: tuple[float, ...]
    noise_variance: float


class Calibrator:
    """Collects an empty-room recording and turns it into a baseline."""

    def __init__(self, n_sub: int = N_SUB) -> None:
        self._n = n_sub
        self._sum = [0.0] * n_sub
        self._sum_sq = [0.0] * n_sub
        self._samples = 0

    @property
    def count(self) -> int:
        return self._samples

    def add(self, frame: list[float]) -> None:
        if len(frame) != self._n:
            raise ValueError(f"expected {self._n} subcarriers, got {len(frame)}")
        for k, value in enumerate(frame):
            self._sum[k] += value
            self._sum_sq[k] += value * value
        self._samples += 1

    def finish(self) -> Baseline:
        if self._samples == 0:
            raise ValueError("calibration needs at least one frame")
        mean: list[float] = []
        variance = 0.0
        for k in range(self._n):
            m = self._sum[k] / self._samples
            mean.append(m)
            variance += max(self._sum_sq[k] / self._samples - m * m, 0.0)
        return Baseline(tuple(mean), max(variance / self._n, NOISE_FLOOR_MIN))


class MotionDetector:
    def __init__(self, n_sub: int = N_SUB, window: int = WINDOW) -> None:
        self._n = n_sub
        self._window = window
        self._ring: deque[list[float]] = deque(maxlen=window)
        self._noise_variance = 1.0

    def set_noise_variance(self, value: float) -> None:
        self._noise_variance = value

    def push(self, frame: list[float]) -> None:
        if len(frame) != self._n:
            raise ValueError(f"expected {self._n} subcarriers, got {len(frame)}")
        self._ring.append(frame)

    def reset(self) -> None:
        self._ring.clear()

    @property
    def ready(self) -> bool:
        return len(self._ring) >= self._window

    def score(self) -> float:
        n = len(self._ring)
        if n < 2:
            return 0.0
        total = 0.0
        for k in range(self._n):
            mean = sum(row[k] for row in self._ring) / n
            variance = sum((row[k] - mean) ** 2 for row in self._ring)
            total += variance / (n - 1)
        return total / self._n / self._noise_variance


def classify(score: float) -> DetectorState:
    if score >= T_MOVE:
        return DetectorState.MOVE
    if score <= T_STILL:
        return DetectorState.STILL
    return DetectorState.UNKNOWN
