"""Backend fixtures.

Fixed schedule (ms of session time) for ``test_config``:
COUNTDOWN [0,1000) -> GREEN [1000,3000) -> RED_GRACE [3000,3500) -> RED [3500,4500) -> GREEN ...
"""

from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
import pytest_asyncio
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import MotionState, ObservationQuality, ObservationScope
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.game.clock import ManualClock

from services.coordinator import Coordinator
from services.event_bus import EventBus


def make_test_config(**overrides: Any) -> GameConfig:
    values: dict[str, Any] = {
        "player_count": 1,
        "countdown_ms": 1000,
        "green_min_ms": 2000,
        "green_max_ms": 2000,
        "red_grace_ms": 500,
        "red_min_ms": 1000,
        "red_max_ms": 1000,
        "seed": 1,
    }
    values.update(overrides)
    return GameConfig(**values)


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock(start_ms=50_000)


@pytest.fixture
def make_coordinator(clock: ManualClock) -> Callable[..., Coordinator]:
    def factory(**kwargs: Any) -> Coordinator:
        kwargs.setdefault("config", make_test_config())
        kwargs.setdefault("run_loops", False)
        kwargs.setdefault("bus", EventBus(time_ms=lambda: 1_700_000_000_000))
        return Coordinator(clock=clock, **kwargs)

    return factory


@pytest_asyncio.fixture
async def coord(make_coordinator: Callable[..., Coordinator]) -> AsyncIterator[Coordinator]:
    coordinator = make_coordinator()
    await coordinator.startup()
    yield coordinator
    await coordinator.shutdown()


@pytest.fixture
def make_obs() -> Callable[..., MotionObservation]:
    counter = iter(range(1, 100_000))

    def factory(
        coordinator: Coordinator,
        motion: MotionState = MotionState.MOVE,
        *,
        sequence: int | None = None,
        time_ms: int | None = None,
        track: str | None = None,
        zone: str | None = None,
        quality: ObservationQuality = ObservationQuality.VALID,
        source_id: str = "mock-1",
    ) -> MotionObservation:
        n = next(counter)
        seq = sequence if sequence is not None else n
        return MotionObservation(
            observation_id=f"test-{n}",
            session_id=coordinator.engine.get_state().session_id,
            source_id=source_id,
            sequence=seq,
            session_time_ms=(
                time_ms if time_ms is not None else coordinator.engine.session_time_ms()
            ),
            timestamp_ms=1_700_000_000_000,
            scope=ObservationScope.PERSON if track is not None else ObservationScope.ZONE,
            track_id=track,
            motion=motion,
            quality=quality,
            zone_id=zone,
        )

    return factory


@pytest.fixture
def drain() -> Callable[[Any], list[dict[str, Any]]]:
    """Pop everything currently queued for a bus subscriber."""

    def pop_all(subscriber: Any) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        while not subscriber.queue.empty():
            items.append(subscriber.queue.get_nowait())
        return items

    return pop_all


@pytest.fixture
def types() -> Callable[[list[dict[str, Any]]], list[str]]:
    return lambda events: [e["type"] for e in events]
