"""End-to-end with the real tick loop and the mock source (real, short time scales)."""

import asyncio
import json

import pytest
import pytest_asyncio
from rlgl_core.contracts.api import SourceSelection
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import GamePhase, RoundEndReason, SourceMode, SourceStatus

from providers.registry import default_registry
from services.coordinator import Coordinator

FAST = GameConfig(
    countdown_ms=0,
    green_min_ms=150,
    green_max_ms=150,
    red_grace_ms=0,
    red_min_ms=300,
    red_max_ms=300,
    unknown_abort_ms=400,
    seed=1,
)


@pytest_asyncio.fixture
async def live():
    coordinator = Coordinator(
        config=FAST, run_loops=True, tick_interval_s=0.01, mock_interval_s=0.01
    )
    await coordinator.startup()
    yield coordinator
    await coordinator.shutdown()


async def wait_for(predicate, timeout_s: float = 3.0) -> None:
    async with asyncio.timeout(timeout_s):
        while not predicate():
            await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_continuous_mock_keeps_the_round_alive_past_the_source_timeout(live):
    subscriber = live.bus.subscribe()
    await live.start_game()
    # unknown_abort_ms is 400 ms: a silent source would end the round well before 1.2 s.
    await wait_for(lambda: live.snapshot().phase == GamePhase.RED)
    await asyncio.sleep(0.2)  # still RED (300 ms) only if observations keep arriving
    await wait_for(lambda: subscriber.queue.qsize() > 5)
    await asyncio.sleep(0.9)
    snapshot = live.snapshot()
    assert snapshot.phase in (GamePhase.GREEN, GamePhase.RED, GamePhase.RED_GRACE)
    assert snapshot.result is None  # STILL observations never violate nor time out
    await live.stop_game()
    assert live.snapshot().result.reason == RoundEndReason.STOPPED


@pytest.mark.asyncio
async def test_moving_mock_causes_a_violation_in_red(live):
    await live.select_source(SourceSelection(mode=SourceMode.MOCK, scenario_id="move"))
    await live.start_game()
    await wait_for(lambda: live.snapshot().phase == GamePhase.FINISHED)
    assert live.snapshot().result.reason == RoundEndReason.VIOLATION


@pytest.mark.asyncio
async def test_unknown_mock_aborts_with_source_unavailable(live):
    await live.select_source(SourceSelection(mode=SourceMode.MOCK, scenario_id="unknown"))
    await live.start_game()
    await wait_for(lambda: live.snapshot().phase == GamePhase.FINISHED)
    assert live.snapshot().result.reason == RoundEndReason.SOURCE_UNAVAILABLE


@pytest.mark.asyncio
async def test_reset_starts_a_clean_new_round_without_stale_observations(live):
    await live.start_game()
    first = live.snapshot().session_id
    await live.reset_game()
    await live.start_game()
    assert live.snapshot().session_id != first
    await wait_for(lambda: live.snapshot().phase == GamePhase.GREEN)
    assert live.snapshot().result is None


@pytest.mark.asyncio
async def test_replay_eof_during_a_round_aborts_with_source_unavailable(tmp_path):
    folder = tmp_path / "short"
    folder.mkdir()
    (folder / "scenario.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "scenarioId": "short",
                "gameMode": "B",
                "durationMs": 100,
                "provenance": {"kind": "scripted"},
            }
        ),
        encoding="utf-8",
    )
    rows = [
        {"tMs": t, "scope": "zone", "motion": "still", "quality": "valid"} for t in (0, 50, 100)
    ]
    (folder / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    config = GameConfig(countdown_ms=0, green_min_ms=5000, green_max_ms=5000, seed=1)
    coordinator = Coordinator(
        config=config,
        run_loops=True,
        tick_interval_s=0.01,
        providers=default_registry(scenarios_dir=tmp_path),
    )
    await coordinator.startup()
    try:
        await coordinator.select_source(SourceSelection(mode=SourceMode.REPLAY, dataset_id="short"))
        await coordinator.start_game()
        await wait_for(lambda: coordinator.snapshot().phase == GamePhase.FINISHED)
        assert coordinator.snapshot().result.reason == RoundEndReason.SOURCE_UNAVAILABLE
        assert coordinator.source_status().state == SourceStatus.ERROR
    finally:
        await coordinator.shutdown()
