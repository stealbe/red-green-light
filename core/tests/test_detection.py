"""The Python detector must behave like apps/web/src/csi/detector.ts (same fixture, both sides)."""

import json
from pathlib import Path

import pytest

from rlgl_core.contracts.csi import CSIOrigin
from rlgl_core.csi.simulator import SyntheticCsiGenerator
from rlgl_core.detection import (
    DECISION_EVERY,
    T_MOVE,
    T_STILL,
    WINDOW,
    Calibrator,
    DetectorState,
    MotionDetector,
    MotionPipeline,
    classify,
)

FIXTURE = Path(__file__).resolve().parents[2] / "simulation" / "csi" / "detector-parity.json"


@pytest.fixture(scope="module")
def fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_matches_the_typescript_detector(fixture: dict) -> None:
    calibrator = Calibrator()
    for row in fixture["calibration"]:
        calibrator.add(row)
    baseline = calibrator.finish()
    # The TS side uses float32, so allow a small relative difference.
    assert baseline.noise_variance == pytest.approx(fixture["noiseVariance"], rel=1e-4)

    detector = MotionDetector()
    detector.set_noise_variance(baseline.noise_variance)
    for i, row in enumerate(fixture["frames"]):
        detector.push(row)
        expected = fixture["scores"][i]
        assert detector.score() == pytest.approx(expected, rel=2e-3, abs=1e-3), f"frame {i}"
        if (
            expected < T_STILL * 0.8
            or T_STILL * 1.2 < expected < T_MOVE * 0.8
            or expected > T_MOVE * 1.2
        ):
            assert classify(detector.score()).value == fixture["states"][i], f"frame {i}"


def test_thresholds_and_the_unknown_band() -> None:
    assert (T_STILL, T_MOVE) == (5.0, 20.0)
    assert classify(1.0) is DetectorState.STILL
    assert classify(T_STILL) is DetectorState.STILL
    assert classify(12.0) is DetectorState.UNKNOWN
    assert classify(T_MOVE) is DetectorState.MOVE


def test_score_needs_two_samples_and_ready_needs_a_full_window() -> None:
    detector = MotionDetector(n_sub=2)
    assert detector.score() == 0.0
    detector.push([1.0, 1.0])
    assert detector.score() == 0.0
    assert not detector.ready
    for _ in range(WINDOW):
        detector.push([1.0, 1.0])
    assert detector.ready
    assert detector.score() == 0.0


def test_calibrator_validates_input() -> None:
    with pytest.raises(ValueError):
        Calibrator().finish()
    with pytest.raises(ValueError):
        Calibrator(3).add([1.0, 2.0])


def _run(generator: SyntheticCsiGenerator, pipeline: MotionPipeline, frames: int) -> list:
    decisions = []
    for _ in range(frames):
        decision = pipeline.push(generator.next_frame())
        if decision:
            decisions.append(decision)
    return decisions


def test_pipeline_on_synthetic_frames_separates_still_from_moving() -> None:
    generator = SyntheticCsiGenerator(seed=7)
    pipeline = MotionPipeline()
    for _ in range(150):
        frame = generator.next_frame()
        assert frame.origin is CSIOrigin.SYNTHETIC
        pipeline.add_calibration(frame)
    baseline = pipeline.finish_calibration()
    assert baseline.noise_variance > 0

    still = _run(generator, pipeline, WINDOW + 5 * DECISION_EVERY)
    assert still and all(d.state is DetectorState.STILL for d in still)
    assert all(d.score < T_STILL for d in still)

    generator.moving = True
    moving = _run(generator, pipeline, WINDOW + 5 * DECISION_EVERY)
    assert moving[-1].state is DetectorState.MOVE
    assert moving[-1].score > T_MOVE


def test_pipeline_requires_calibration() -> None:
    with pytest.raises(RuntimeError):
        MotionPipeline().push(SyntheticCsiGenerator().next_frame())
