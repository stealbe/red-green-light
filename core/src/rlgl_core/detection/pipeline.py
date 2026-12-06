"""Frames -> amplitudes -> detector -> decisions. Source-agnostic: it only sees ``CSIFrame``."""

from dataclasses import dataclass

from rlgl_core.contracts.csi import CSIFrame
from rlgl_core.csi.amplitude import amplitudes

from .detector import (
    DECISION_EVERY,
    N_SUB,
    Baseline,
    Calibrator,
    DetectorState,
    MotionDetector,
    classify,
)


@dataclass(frozen=True, slots=True)
class Decision:
    state: DetectorState
    score: float
    sequence: int


class MotionPipeline:
    """Calibrate on an empty room, then emit a decision every ``decision_every`` frames."""

    def __init__(self, decision_every: int = DECISION_EVERY) -> None:
        self._every = decision_every
        self._calibrator = Calibrator(N_SUB)
        self._detector = MotionDetector(N_SUB)
        self._baseline: Baseline | None = None
        self._since_decision = 0

    @property
    def calibrated(self) -> bool:
        return self._baseline is not None

    @property
    def calibration_frames(self) -> int:
        return self._calibrator.count

    @property
    def baseline(self) -> Baseline | None:
        return self._baseline

    def add_calibration(self, frame: CSIFrame) -> None:
        self._calibrator.add(amplitudes(frame))

    def finish_calibration(self) -> Baseline:
        self._baseline = self._calibrator.finish()
        self._detector.set_noise_variance(self._baseline.noise_variance)
        self._detector.reset()
        self._since_decision = 0
        return self._baseline

    def push(self, frame: CSIFrame) -> Decision | None:
        if self._baseline is None:
            raise RuntimeError("pipeline is not calibrated")
        self._detector.push(amplitudes(frame))
        self._since_decision += 1
        if not self._detector.ready or self._since_decision < self._every:
            return None
        self._since_decision = 0
        score = self._detector.score()
        return Decision(classify(score), score, frame.sequence)
