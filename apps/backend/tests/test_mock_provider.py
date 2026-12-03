import pytest
from rlgl_core.contracts.enums import (
    GameMode,
    MotionState,
    ObservationQuality,
    ObservationScope,
    SourceMode,
)
from rlgl_core.contracts.sources import SessionContext, SourceConfig

from providers.base import RoundProfile, SourceError
from providers.mock import FINISH_AFTER_MS, MockProvider

CONTEXT = SessionContext(session_id="s-1", generation=3)


async def open_provider(scenario: str, now: list[int] | None = None) -> MockProvider:
    clock = now if now is not None else [0]
    provider = MockProvider(
        session_time_ms=lambda: clock[0], interval_s=0.001, timestamp_ms=lambda: 42
    )
    await provider.open(
        SourceConfig(source_id="mock-1", mode=SourceMode.MOCK, scenario_id=scenario)
    )
    await provider.calibrate()
    return provider


async def take(provider: MockProvider, count: int):
    stream = provider.stream(CONTEXT)
    try:
        return [observation async for _, observation in _enumerate(stream, count)]
    finally:
        await stream.aclose()


async def _enumerate(stream, count):
    index = 0
    async for observation in stream:
        yield index, observation
        index += 1
        if index >= count:
            return


@pytest.mark.asyncio
async def test_b_emits_continuous_valid_zone_observations():
    provider = await open_provider("still")
    observations = await take(provider, 5)
    assert [o.sequence for o in observations] == [1, 2, 3, 4, 5]
    assert len({o.observation_id for o in observations}) == 5
    for o in observations:
        assert (o.scope, o.track_id) == (ObservationScope.ZONE, None)
        assert (o.motion, o.quality) == (MotionState.STILL, ObservationQuality.VALID)
        assert (o.session_id, o.source_id, o.timestamp_ms) == ("s-1", "mock-1", 42)


@pytest.mark.asyncio
async def test_move_and_unknown_scenarios():
    move = (await take(await open_provider("move"), 1))[0]
    assert (move.motion, move.quality) == (MotionState.MOVE, ObservationQuality.VALID)
    unknown = (await take(await open_provider("unknown"), 1))[0]
    assert (unknown.motion, unknown.quality) == (
        MotionState.UNKNOWN,
        ObservationQuality.UNAVAILABLE,
    )


@pytest.mark.asyncio
async def test_a_emits_one_person_observation_per_track_with_increasing_sequence():
    provider = await open_provider("still")
    provider.prepare(RoundProfile(GameMode.A, 3, "finish"))
    observations = await take(provider, 6)
    assert [o.track_id for o in observations[:3]] == ["track-1", "track-2", "track-3"]
    assert all(o.scope == ObservationScope.PERSON for o in observations)
    assert [o.sequence for o in observations] == [1, 2, 3, 4, 5, 6]
    assert provider.track_ids(2) == ["track-1", "track-2"]


@pytest.mark.asyncio
async def test_finish_scenario_moves_track_one_to_the_finish_zone_after_a_delay():
    now = [FINISH_AFTER_MS - 1]
    provider = await open_provider("finish", now)
    provider.prepare(RoundProfile(GameMode.A, 2, "goal"))
    assert {o.zone_id for o in await take(provider, 2)} == {"playfield"}
    now[0] = FINISH_AFTER_MS
    first, second = await take(provider, 2)
    assert (first.track_id, first.zone_id) == ("track-1", "goal")
    assert (second.track_id, second.zone_id) == ("track-2", "playfield")


@pytest.mark.asyncio
async def test_lifecycle_errors():
    provider = MockProvider(session_time_ms=lambda: 0)
    with pytest.raises(RuntimeError):
        await provider.calibrate()
    with pytest.raises(RuntimeError):
        await anext(provider.stream(CONTEXT))
    with pytest.raises(SourceError) as unknown:
        await provider.open(SourceConfig(source_id="x", mode=SourceMode.MOCK, scenario_id="nope"))
    assert (unknown.value.status, unknown.value.code) == (404, "UNKNOWN_SCENARIO")
    with pytest.raises(ValueError):
        await provider.open(SourceConfig(source_id="x", mode=SourceMode.REPLAY))
    await provider.close()
    await provider.close()  # idempotent
    assert provider.capabilities.supports_zone_motion
    assert not provider.capabilities.supports_position  # no fabricated positions
