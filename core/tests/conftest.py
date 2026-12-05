"""Shared fixtures. Fixed schedule (ms) with the defaults below:

COUNTDOWN [0,1000) -> GREEN [1000,3000) -> RED_GRACE [3000,3500) -> RED [3500,4500)
-> GREEN [4500,6500) -> RED_GRACE [6500,7000) -> RED [7000,8000) ...
"""

from collections.abc import Callable

import pytest

from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    GameMode,
    MotionState,
    ObservationQuality,
    ObservationScope,
)
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.game.clock import ManualClock
from rlgl_core.game.engine import GameEngine

SESSION_ID = "session-1"

GREEN_1 = 1000
GRACE_1 = 3000
RED_1 = 3500
GREEN_2 = 4500


def make_config(**overrides: object) -> GameConfig:
    values: dict[str, object] = {
        "game_mode": GameMode.B,
        "player_count": 1,
        "countdown_ms": 1000,
        "green_min_ms": 2000,
        "green_max_ms": 2000,
        "red_grace_ms": 500,
        "red_min_ms": 1000,
        "red_max_ms": 1000,
        "round_timeout_ms": 60000,
        "observation_max_age_ms": 1000,
        "unknown_abort_ms": 5000,
        "seed": 1,
    }
    values.update(overrides)
    return GameConfig(**values)  # type: ignore[arg-type]


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock(start_ms=100_000)


@pytest.fixture
def make_engine(clock: ManualClock) -> Callable[..., GameEngine]:
    def factory(**config_overrides: object) -> GameEngine:
        return GameEngine(SESSION_ID, make_config(**config_overrides), clock)

    return factory


@pytest.fixture
def make_obs() -> Callable[..., MotionObservation]:
    counter = iter(range(1, 10_000))

    def factory(
        time_ms: int,
        motion: MotionState = MotionState.MOVE,
        *,
        track: str | None = None,
        quality: ObservationQuality = ObservationQuality.VALID,
        zone: str | None = None,
        session_id: str = SESSION_ID,
    ) -> MotionObservation:
        n = next(counter)
        return MotionObservation(
            observation_id=f"obs-{n}",
            session_id=session_id,
            source_id="mock-1",
            sequence=n,
            session_time_ms=time_ms,
            timestamp_ms=1_700_000_000_000 + time_ms,
            scope=ObservationScope.PERSON if track is not None else ObservationScope.ZONE,
            track_id=track,
            motion=motion,
            quality=quality,
            zone_id=zone,
        )

    return factory
