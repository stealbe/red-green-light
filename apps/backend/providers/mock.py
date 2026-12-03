"""Mock observation source: engineering-only, scripted MOVE/STILL/UNKNOWN.

It emits normalized observations continuously (so the source watchdog never fires by itself)
and is labelled ``mock`` everywhere. It says nothing about real-world RF sensing accuracy.
"""

import asyncio
from collections.abc import AsyncIterator, Callable

from rlgl_core.contracts.enums import (
    GameMode,
    MotionState,
    ObservationQuality,
    ObservationScope,
    SourceMode,
)
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.sources import SessionContext, SourceCapabilities, SourceConfig

from services.event_bus import unix_ms

MOCK_SOURCE_ID = "mock-1"
DEFAULT_SCENARIO = "still"
FINISH_AFTER_MS = 8000
PLAYFIELD_ZONE = "playfield"

# scenario -> (motion, quality)
SCENARIOS: dict[str, tuple[MotionState, ObservationQuality]] = {
    "still": (MotionState.STILL, ObservationQuality.VALID),
    "move": (MotionState.MOVE, ObservationQuality.VALID),  # violates in the first RED
    "unknown": (MotionState.UNKNOWN, ObservationQuality.UNAVAILABLE),  # source-loss demo
    "finish": (MotionState.STILL, ObservationQuality.VALID),  # A: track-1 reaches the finish
}


def mock_track_ids(count: int) -> list[str]:
    """Fixed mock identity mapping: player i <-> ``track-i`` (known mapping for mock only)."""
    return [f"track-{i}" for i in range(1, count + 1)]


class MockProvider:
    def __init__(
        self,
        *,
        session_time_ms: Callable[[], int],
        interval_s: float = 0.1,
        timestamp_ms: Callable[[], int] = unix_ms,
    ) -> None:
        self._session_time_ms = session_time_ms
        self._interval_s = interval_s
        self._timestamp_ms = timestamp_ms
        self._scenario = DEFAULT_SCENARIO
        self._opened = False
        self._game_mode = GameMode.B
        self._player_count = 1
        self._finish_zone_id = "finish"

    @property
    def capabilities(self) -> SourceCapabilities:
        # Honest capabilities: scripted person motion and tracks, but no positions.
        return SourceCapabilities(
            supports_csi=False,
            supports_zone_motion=True,
            supports_person_motion=True,
            supports_tracking=True,
            supports_position=False,
        )

    @property
    def scenario(self) -> str:
        return self._scenario

    def track_ids(self, count: int) -> list[str]:
        return mock_track_ids(count)

    def prepare(self, *, game_mode: GameMode, player_count: int, finish_zone_id: str) -> None:
        """Describe the upcoming round so A emits person observations for each track."""
        self._game_mode = game_mode
        self._player_count = player_count
        self._finish_zone_id = finish_zone_id

    async def open(self, config: SourceConfig) -> None:
        if config.mode != SourceMode.MOCK:
            raise ValueError("MockProvider only supports mock mode")
        scenario = config.scenario_id or DEFAULT_SCENARIO
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown mock scenario: {scenario}")
        self._scenario = scenario
        self._opened = True

    async def calibrate(self) -> None:
        if not self._opened:
            raise RuntimeError("Source is not open")

    async def stream(self, context: SessionContext) -> AsyncIterator[MotionObservation]:
        if not self._opened:
            raise RuntimeError("Source is not open")
        sequence = 0
        while True:
            now_ms = max(0, self._session_time_ms())
            for scope, track_id, zone_id in self._targets(now_ms):
                sequence += 1
                yield self._observation(context, sequence, now_ms, scope, track_id, zone_id)
            await asyncio.sleep(self._interval_s)

    async def close(self) -> None:
        self._opened = False

    def _targets(self, now_ms: int) -> list[tuple[ObservationScope, str | None, str | None]]:
        if self._game_mode == GameMode.B:
            return [(ObservationScope.ZONE, None, None)]
        targets: list[tuple[ObservationScope, str | None, str | None]] = []
        for index, track_id in enumerate(mock_track_ids(self._player_count)):
            at_finish = self._scenario == "finish" and index == 0 and now_ms >= FINISH_AFTER_MS
            zone = self._finish_zone_id if at_finish else PLAYFIELD_ZONE
            targets.append((ObservationScope.PERSON, track_id, zone))
        return targets

    def _observation(
        self,
        context: SessionContext,
        sequence: int,
        now_ms: int,
        scope: ObservationScope,
        track_id: str | None,
        zone_id: str | None,
    ) -> MotionObservation:
        motion, quality = SCENARIOS[self._scenario]
        return MotionObservation(
            observation_id=f"{MOCK_SOURCE_ID}-g{context.generation}-{sequence}",
            session_id=context.session_id,
            source_id=MOCK_SOURCE_ID,
            sequence=sequence,
            session_time_ms=now_ms,
            timestamp_ms=self._timestamp_ms(),
            scope=scope,
            track_id=track_id,
            motion=motion,
            confidence=0.9 if quality == ObservationQuality.VALID else None,
            quality=quality,
            zone_id=zone_id,
        )
