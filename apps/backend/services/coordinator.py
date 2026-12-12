"""Session coordinator: the only writer of game state in the backend.

Serializes every mutation (commands, ticks, observations) behind one lock, owns the active
source and its consumer task, applies the track -> player association policy, filters
duplicate observations, and publishes engine events on the ordered event bus.
"""

import asyncio
import contextlib
import logging
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from pydantic import ValidationError
from rlgl_core.contracts.api import GameSnapshot, SourceSelection
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    GameMode,
    GamePhase,
    MotionState,
    ObservationQuality,
    ObservationScope,
    RoundEndReason,
    SourceMode,
    SourceStatus,
)
from rlgl_core.contracts.events import (
    GameStartedData,
    HeartbeatData,
    SnapshotData,
    SystemErrorData,
    ViolationData,
)
from rlgl_core.contracts.game import PlayerState
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.sources import (
    SessionContext,
    SourceCapabilities,
    SourceConfig,
    SourceStatusPayload,
)
from rlgl_core.game.clock import Clock, MonotonicClock
from rlgl_core.game.engine import RUNNING_PHASES, GameEngine
from rlgl_core.game.events import (
    DomainEvent,
    GameStarted,
    PlayerUpdated,
    RoundFinished,
    ViolationDetected,
)
from rlgl_core.game.exceptions import (
    InvalidPhaseError,
    InvalidRosterError,
    UnsupportedOperationError,
)

from config import settings
from providers.base import IdentityMapper, RoundProfile, SourceError, SourceProvider
from providers.registry import ProviderRegistry, default_registry
from services.errors import AppError
from services.event_bus import EventBus, Subscriber

log = logging.getLogger("rlgl.coordinator")


@contextmanager
def domain_errors() -> Iterator[None]:
    """Translate engine exceptions into API errors (api.md)."""
    try:
        yield
    except InvalidPhaseError as exc:
        raise AppError(409, "INVALID_PHASE", str(exc)) from exc
    except UnsupportedOperationError as exc:
        raise AppError(409, "UNSUPPORTED_OPERATION", str(exc)) from exc
    except InvalidRosterError as exc:
        raise AppError(400, "INVALID_ROSTER", str(exc)) from exc
    except SourceError as exc:
        raise AppError(exc.status, exc.code, exc.message) from exc


def _reason(exc: BaseException) -> str:
    """A short, human-readable cause for the source status line."""
    text = exc.message if isinstance(exc, AppError) else str(exc)
    return text or type(exc).__name__


class Coordinator:
    def __init__(
        self,
        *,
        config: GameConfig | None = None,
        clock: Clock | None = None,
        bus: EventBus | None = None,
        providers: ProviderRegistry | None = None,
        run_loops: bool = True,
        tick_interval_s: float = 0.05,
        mock_interval_s: float = 0.1,
        detection_interval_ms: int = 200,
        heartbeat_interval_s: float = 15.0,
    ) -> None:
        self.clock: Clock = clock if clock is not None else MonotonicClock()
        self.bus = bus if bus is not None else EventBus()
        self.run_loops = run_loops
        self.tick_interval_s = tick_interval_s
        self.mock_interval_s = mock_interval_s
        self.detection_interval_ms = detection_interval_ms  # diagnostics are sampled (5 Hz)
        self.heartbeat_interval_s = heartbeat_interval_s

        game_config = config if config is not None else GameConfig()
        self.engine = GameEngine(self._new_session_id(), game_config, self.clock)
        self.providers = (
            providers
            if providers is not None
            else default_registry(
                scenarios_dir=settings.scenarios_dir,
                mock_interval_s=mock_interval_s,
                csi_settings=settings,
            )
        )
        self.provider: SourceProvider | None = None
        self._source = SourceStatusPayload(
            mode=game_config.source_mode, state=SourceStatus.UNCONFIGURED
        )
        self._lock = asyncio.Lock()
        self._generation = 0
        self._last_sequence: dict[str, int] = {}
        self._zone_motion = MotionState.UNKNOWN
        # Diagnostics sampling is per lane (source + track): one slow track must not hide another.
        self._last_detection_ms: dict[tuple[str, str | None], int] = {}
        self._consumer: asyncio.Task[None] | None = None
        self._tick_task: asyncio.Task[None] | None = None

    # ------------------------------------------------------------------ lifecycle

    async def startup(self) -> None:
        """Open the preferred source (the configured CSI source, else mock); start the tick loop.

        A configured source that cannot be opened (no receiver on that port, ...) must not stop the
        server: the mock source is opened instead and the reason is shown in the source status, so
        the operator sees it in the panel and can retry from there.
        """
        async with self._lock:
            if self._source.state == SourceStatus.UNCONFIGURED:
                preferred = self.providers.preferred
                try:
                    await self._activate_source(SourceSelection(mode=preferred), publish=False)
                except Exception as exc:
                    if preferred == SourceMode.MOCK:
                        raise
                    log.warning("The %s source could not be opened: %s", preferred, exc)
                    await self._activate_source(
                        SourceSelection(mode=SourceMode.MOCK), publish=False
                    )
                    # after " | ": the panel shows it as a warning; the description stays first
                    self._set_source(
                        message=f"{self._source.message or 'mock'} | {preferred} source could not "
                        f"be opened ({_reason(exc)}); the mock source is used instead",
                        publish=False,
                    )
        if self.run_loops and self._tick_task is None:
            self._tick_task = asyncio.create_task(self._tick_loop(), name="rlgl-tick")

    async def shutdown(self) -> None:
        if self._tick_task is not None:
            self._tick_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._tick_task
            self._tick_task = None
        async with self._lock:
            await self._stop_consumer()
            if self.provider is not None:
                await self.provider.close()

    async def _tick_loop(self) -> None:
        while True:
            await asyncio.sleep(self.tick_interval_s)
            try:
                await self.tick()
            except Exception:
                log.exception("Tick failed")

    # -------------------------------------------------------------------- queries

    def snapshot(self) -> GameSnapshot:
        return self._snapshot(self.bus.last_sequence)

    def config(self) -> GameConfig:
        return self.engine.get_state().config

    def source_status(self) -> SourceStatusPayload:
        return self._source

    def players(self) -> tuple[PlayerState, ...]:
        return self.engine.get_state().players

    def open_subscription(self) -> tuple[Subscriber, dict[str, Any]]:
        """Atomically register a subscriber and capture the initial ``system.snapshot``."""
        subscriber = self.bus.subscribe()
        sequence = self.bus.last_sequence
        wire = self.bus.build(
            "system.snapshot",
            SnapshotData(game=self._snapshot(sequence), source=self._source),
            sequence=sequence,
            **self._context(),
        )
        return subscriber, wire

    def heartbeat(self) -> dict[str, Any]:
        """Connection-local; reports the last published sequence without advancing it."""
        sequence = self.bus.last_sequence
        health = "degraded" if self._source.state == SourceStatus.ERROR else "ok"
        return self.bus.build(
            "system.heartbeat",
            HeartbeatData(
                server_time_ms=self.bus.now_ms(), latest_sequence=sequence, health=health
            ),
            sequence=sequence,
            session_id=None,
            session_time_ms=None,
        )

    # ------------------------------------------------------------------- commands

    async def start_game(self, roster: Sequence[str] | None = None) -> GameSnapshot:
        async with self._lock:
            engine = self.engine
            if engine.current_phase != GamePhase.IDLE:
                raise AppError(409, "INVALID_PHASE", "Reset the round before starting.")
            config = self._config_for_roster(roster)
            provider = self._require_compatible_source(config)

            if config != engine.get_state().config:
                engine.configure(config)
            with domain_errors():
                # Resolve the association first so a refusal leaves the engine untouched.
                track_ids = (
                    provider.track_ids(config.player_count)
                    if config.game_mode == GameMode.A and isinstance(provider, IdentityMapper)
                    else []
                )
                provider.prepare(
                    RoundProfile(
                        game_mode=config.game_mode,
                        player_count=config.player_count,
                        finish_zone_id=config.finish_zone_id,
                    )
                )
                self._reset_round_state()
                events = list(engine.start(roster=roster, session_id=self._new_session_id()))
                for player, track_id in zip(engine.get_state().players, track_ids, strict=False):
                    events.extend(engine.bind_track(player.player_id, track_id))
            self._publish(events)
            self._start_consumer(provider)
            return self._snapshot(self.bus.last_sequence)

    async def stop_game(self) -> GameSnapshot:
        async with self._lock:
            with domain_errors():
                events = self.engine.stop()
            self._publish(events)
            await self._after_events()
            return self._snapshot(self.bus.last_sequence)

    async def reset_game(self) -> GameSnapshot:
        async with self._lock:
            with domain_errors():
                events = self.engine.reset()
            self._reset_round_state()
            await self._stop_consumer()
            self._publish(events)
            return self._snapshot(self.bus.last_sequence)

    async def finish_game(self) -> GameSnapshot:
        async with self._lock:
            with domain_errors():
                events = self.engine.confirm_finish()
            self._publish(events)
            await self._after_events()
            return self._snapshot(self.bus.last_sequence)

    async def set_config(self, config: GameConfig) -> GameConfig:
        async with self._lock:
            if config.source_mode != self._source.mode:
                raise AppError(
                    400,
                    "SOURCE_MODE_MISMATCH",
                    "Change the source mode through /api/source, not /api/config.",
                )
            with domain_errors():
                self.engine.configure(config)
            self._publish_state()
            return config

    async def select_source(self, selection: SourceSelection) -> SourceStatusPayload:
        async with self._lock:
            if self.engine.current_phase != GamePhase.IDLE:
                raise AppError(409, "INVALID_PHASE", "The source can only change in IDLE.")
            return await self._activate_source(selection)

    async def calibrate_source(self) -> SourceStatusPayload:
        async with self._lock:
            if self.engine.current_phase in RUNNING_PHASES:
                raise AppError(409, "INVALID_PHASE", "Cannot calibrate during a round.")
            if self.provider is None:
                raise AppError(409, "SOURCE_NOT_READY", "No source is selected.")
            self._set_source(state=SourceStatus.CALIBRATING, message=None)
            await self.provider.calibrate()
            self._set_source(state=SourceStatus.READY)
            return self._source

    # ------------------------------------------------------------ time and input

    async def tick(self) -> None:
        async with self._lock:
            self._publish(self.engine.tick())
            await self._after_events()

    async def ingest(self, observation: MotionObservation, generation: int | None = None) -> None:
        """Admit one observation: drop closed-generation data and sequence duplicates."""
        async with self._lock:
            if generation is not None and generation != self._generation:
                return  # data from a closed source session
            if self.engine.current_phase not in RUNNING_PHASES:
                return
            last = self._last_sequence.get(observation.source_id)
            if last is not None and observation.sequence <= last:
                return  # duplicate or out-of-order
            self._last_sequence[observation.source_id] = observation.sequence

            if observation.scope == ObservationScope.ZONE:
                valid = observation.quality == ObservationQuality.VALID
                self._zone_motion = observation.motion if valid else MotionState.UNKNOWN
            self._publish_detection(observation)
            self._publish(self.engine.process_observation(observation))
            await self._after_events()

    # ------------------------------------------------------------------ internals

    @staticmethod
    def _new_session_id() -> str:
        return f"session-{uuid.uuid4().hex[:8]}"

    def _reset_round_state(self) -> None:
        self._last_sequence = {}
        self._zone_motion = MotionState.UNKNOWN
        self._last_detection_ms = {}

    def _config_for_roster(self, roster: Sequence[str] | None) -> GameConfig:
        config = self.engine.get_state().config
        if roster is None or len(roster) == config.player_count:
            return config
        try:
            return GameConfig.model_validate({**config.model_dump(), "player_count": len(roster)})
        except ValidationError as exc:
            raise AppError(
                400, "INVALID_ROSTER", "Roster size is invalid for the selected mode."
            ) from exc

    def _require_compatible_source(self, config: GameConfig) -> SourceProvider:
        provider = self.provider
        if provider is None or self._source.state != SourceStatus.READY:
            raise AppError(409, "SOURCE_NOT_READY", "The source is not ready.")
        caps = self._source.capabilities
        if config.game_mode == GameMode.B:
            supported = caps.supports_zone_motion or caps.supports_person_motion
        else:
            supported = caps.supports_person_motion and caps.supports_tracking
        if not supported:
            raise AppError(
                409,
                "UNSUPPORTED_CAPABILITY",
                f"The source cannot provide the capabilities required by mode {config.game_mode}.",
            )
        if config.game_mode == GameMode.A and not isinstance(provider, IdentityMapper):
            raise AppError(
                409,
                "IDENTITY_UNVERIFIED",
                "Mode A needs a verified track-to-player association for this source.",
            )
        return provider

    async def _activate_source(
        self, selection: SourceSelection, *, publish: bool = True
    ) -> SourceStatusPayload:
        """Swap the active source. The previous one stays active if the new one fails to open."""
        with domain_errors():
            provider = self.providers.create(selection.mode, self.engine.session_time_ms)
        previous = self._source
        self._set_source(
            mode=selection.mode,
            source_id=provider.source_id,
            state=SourceStatus.LOADING,
            capabilities=SourceCapabilities(),
            message=None,
            publish=publish,
        )
        try:
            with domain_errors():
                await provider.open(
                    SourceConfig(
                        source_id=provider.source_id,
                        mode=selection.mode,
                        dataset_id=selection.dataset_id,
                        scenario_id=selection.scenario_id,
                    )
                )
                await provider.calibrate()
        except Exception:
            await provider.close()
            self._source = previous
            if publish:
                self.bus.publish("source.updated", previous, **self._context())
            raise

        old, self.provider = self.provider, provider
        if old is not None:
            await old.close()
        self._set_source(
            state=SourceStatus.READY,
            capabilities=provider.capabilities,
            message=provider.describe(),
            publish=publish,
        )
        config = self.engine.get_state().config
        if config.source_mode != selection.mode:
            self.engine.configure(config.model_copy(update={"source_mode": selection.mode}))
            if publish:
                self._publish_state()
        return self._source

    def _set_source(self, *, publish: bool = True, **changes: Any) -> None:
        self._source = self._source.model_copy(update=changes)
        if publish:
            self.bus.publish("source.updated", self._source, **self._context())

    def _start_consumer(self, provider: SourceProvider) -> None:
        self._generation += 1
        if not self.run_loops:
            return
        context = SessionContext(
            session_id=self.engine.get_state().session_id, generation=self._generation
        )
        self._consumer = asyncio.create_task(
            self._consume(provider, context), name=f"rlgl-source-{context.generation}"
        )

    async def _stop_consumer(self) -> None:
        self._generation += 1  # invalidates anything still in flight
        task, self._consumer = self._consumer, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _consume(self, provider: SourceProvider, context: SessionContext) -> None:
        try:
            async for observation in provider.stream(context):
                if context.generation != self._generation:
                    return
                await self.ingest(observation, context.generation)
            await self._source_lost(context.generation, "The source stream ended.")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.exception("Source failed")
            await self._source_lost(context.generation, f"The source failed: {exc}")

    async def _source_lost(self, generation: int, message: str) -> None:
        async with self._lock:
            if generation != self._generation or self.engine.current_phase not in RUNNING_PHASES:
                return
            events = self.engine.stop(RoundEndReason.SOURCE_UNAVAILABLE)
            self._set_source(state=SourceStatus.ERROR, message=message)
            self.bus.publish(
                "system.error",
                SystemErrorData(code="SOURCE_UNAVAILABLE", message=message, recoverable=True),
                **self._context(),
            )
            self._publish(events)
            await self._after_events()

    async def _after_events(self) -> None:
        """Stop the source consumer once the round has ended."""
        if self.engine.current_phase == GamePhase.FINISHED and self._consumer is not None:
            await self._stop_consumer()

    # ---------------------------------------------------------------- publishing

    def _context(self, session_time_ms: int | None = None) -> dict[str, Any]:
        """Envelope session fields: both present during/after a round, both null in IDLE."""
        if self.engine.current_phase == GamePhase.IDLE:
            return {"session_id": None, "session_time_ms": None}
        time_ms = self.engine.session_time_ms() if session_time_ms is None else session_time_ms
        return {
            "session_id": self.engine.get_state().session_id,
            "session_time_ms": max(0, time_ms),
        }

    def _snapshot(self, last_event_sequence: int) -> GameSnapshot:
        state = self.engine.get_state()
        if state.phase.type == GamePhase.IDLE:
            return GameSnapshot(
                revision=state.revision,
                game_mode=state.config.game_mode,
                source_mode=state.config.source_mode,
                last_event_sequence=last_event_sequence,
            )
        return GameSnapshot(
            session_id=state.session_id,
            revision=state.revision,
            phase=state.phase.type,
            game_mode=state.config.game_mode,
            source_mode=state.config.source_mode,
            session_time_ms=max(0, self.engine.session_time_ms()),
            phase_ends_at_session_ms=state.phase.ends_at_session_ms,
            round_ends_at_session_ms=state.round_ends_at_session_ms,
            players=state.players,
            zone_motion=self._zone_motion,
            result=state.result,
            last_event_sequence=last_event_sequence,
        )

    def _publish_state(self) -> None:
        self.bus.publish("game.state", make_data=self._snapshot, **self._context())

    def _publish_detection(self, observation: MotionObservation) -> None:
        lane = (observation.source_id, observation.track_id)
        last = self._last_detection_ms.get(lane)
        if last is not None and observation.session_time_ms - last < self.detection_interval_ms:
            return
        self._last_detection_ms[lane] = observation.session_time_ms
        self.bus.publish(
            "detection.result",
            observation,
            **self._context(observation.session_time_ms),
        )

    def _publish(self, events: Sequence[DomainEvent]) -> None:
        """Publish engine events after the state commit, then one authoritative game.state."""
        if not events:
            return
        for event in events:
            context = self._context(event.session_time_ms)
            match event:
                case GameStarted():
                    self.bus.publish(
                        "game.started",
                        GameStartedData(session_id=event.session_id, config=event.config),
                        **context,
                    )
                case PlayerUpdated():
                    self.bus.publish("player.updated", event.player, **context)
                case ViolationDetected():
                    self.bus.publish(
                        "game.violation",
                        ViolationData(
                            player_id=event.player_id, observation_id=event.observation_id
                        ),
                        **context,
                    )
                case RoundFinished():
                    self.bus.publish("game.finished", event.result, **context)
                case _:
                    pass  # PhaseChanged / GameReset are conveyed by game.state
        self._publish_state()
