from collections.abc import Iterable, Sequence

from rlgl_core.contracts.base import Identifier
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    GamePhase,
    MotionState,
    ObservationQuality,
    PlayerStatus,
    RoundEndReason,
)
from rlgl_core.contracts.game import GameSession, PhaseState, PlayerState, RoundResult
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.game.clock import Clock, SystemClock
from rlgl_core.game.events import (
    DomainEvent,
    GameReset,
    GameStarted,
    PhaseChanged,
    PlayerUpdated,
    RoundFinished,
    ViolationDetected,
)
from rlgl_core.game.exceptions import (
    InvalidPhaseError,
    InvalidRosterError,
    UnsupportedOperationError,
)
from rlgl_core.game.rules import rules_for
from rlgl_core.game.state_machine import StateMachine
from rlgl_core.game.timing import Timing

RUNNING_PHASES = frozenset(
    {GamePhase.COUNTDOWN, GamePhase.GREEN, GamePhase.RED_GRACE, GamePhase.RED}
)
_NEXT_PHASE = {
    GamePhase.COUNTDOWN: GamePhase.GREEN,
    GamePhase.GREEN: GamePhase.RED_GRACE,
    GamePhase.RED_GRACE: GamePhase.RED,
    GamePhase.RED: GamePhase.GREEN,
}
_STOP_REASONS = frozenset({RoundEndReason.STOPPED, RoundEndReason.SOURCE_UNAVAILABLE})


class GameEngine:
    """Pure domain engine shared by builds A and B.

    No I/O and no real sleeps: time comes from the injected clock and the random phase
    schedule from a seeded RNG. Every mutating method returns the domain events it produced;
    the coordinator publishes them after a successful commit. Observations are expected to
    be normalized; the engine additionally drops wrong-session, future, stale and late ones.

    Deadlines are half-open ``[start, end)``: at an exact boundary the next phase applies.
    Ties at one instant resolve as: round timeout, then source loss, then phase end.
    """

    def __init__(
        self,
        session_id: Identifier,
        config: GameConfig | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.state_machine = StateMachine()
        self.clock: Clock = clock if clock is not None else SystemClock()
        game_config = config if config is not None else GameConfig()
        self.timing = Timing(seed=game_config.seed)
        self.rules = rules_for(game_config.game_mode)
        self._outbox: list[DomainEvent] = []
        # Session time of the last decisive observation; armed at the first GREEN.
        self._last_valid_ms: int | None = None
        self.session = GameSession(
            session_id=session_id,
            config=game_config,
            phase=PhaseState(type=GamePhase.IDLE, started_at_session_ms=0, ends_at_session_ms=None),
            started_at_ms=self.clock.now_ms(),
            players=self._init_players(game_config),
        )

    # ------------------------------------------------------------------ queries

    @property
    def current_phase(self) -> GamePhase:
        return self.session.phase.type

    def get_state(self) -> GameSession:
        return self.session

    def session_time_ms(self) -> int:
        """Elapsed milliseconds of the current session on the injected clock."""
        return self._session_now_ms()

    def get_active_players(self) -> tuple[PlayerState, ...]:
        return tuple(p for p in self.session.players if p.status == PlayerStatus.ACTIVE)

    # ----------------------------------------------------------------- commands

    def configure(self, config: GameConfig) -> None:
        """Replace the configuration. Config is frozen for a round, so IDLE only."""
        self._require_phase(GamePhase.IDLE)
        self.timing = Timing(seed=config.seed)
        self.rules = rules_for(config.game_mode)
        self.session = self.session.model_copy(
            update={
                "config": config,
                "players": self._init_players(config),
                "revision": self.session.revision + 1,
            }
        )

    def start(
        self,
        roster: Sequence[Identifier] | None = None,
        session_id: Identifier | None = None,
    ) -> tuple[DomainEvent, ...]:
        """IDLE -> COUNTDOWN. FINISHED requires reset first."""
        self._require_phase(GamePhase.IDLE)
        if session_id is not None and not session_id.strip():
            raise ValueError("session_id must not be blank")
        config = self.session.config
        players = self._init_players(config, roster)
        self.timing = Timing(seed=config.seed)
        self._last_valid_ms = None
        self.session = self.session.model_copy(
            update={
                "session_id": session_id if session_id is not None else self.session.session_id,
                "started_at_ms": self.clock.now_ms(),
                "players": players,
                "result": None,
                "round_ends_at_session_ms": None,
                "revision": self.session.revision + 1,
            }
        )
        self._emit(GameStarted(0, self.session.session_id, config))
        self._enter(GamePhase.COUNTDOWN, 0)
        return self._drain()

    def tick(self) -> tuple[DomainEvent, ...]:
        """Apply every deadline that is due at the current clock time."""
        self._advance(self._session_now_ms())
        return self._drain()

    def stop(self, reason: RoundEndReason = RoundEndReason.STOPPED) -> tuple[DomainEvent, ...]:
        """Abort a running round. Idempotent in IDLE/FINISHED."""
        if reason not in _STOP_REASONS:
            raise ValueError(f"Unsupported stop reason: {reason}")
        now = self._session_now_ms()
        self._advance(now)
        if self.current_phase in RUNNING_PHASES:
            self._finish(reason, now)
        return self._drain()

    def reset(self) -> tuple[DomainEvent, ...]:
        """Return to IDLE from any phase; a running round is aborted first."""
        now = self._session_now_ms()
        self._advance(now)
        if self.current_phase in RUNNING_PHASES:
            self._finish(RoundEndReason.STOPPED, now)
        if self.current_phase == GamePhase.FINISHED:
            self.state_machine.transition(GamePhase.FINISHED, GamePhase.IDLE)
        self._last_valid_ms = None
        self.timing = Timing(seed=self.session.config.seed)
        self.session = self.session.model_copy(
            update={
                "phase": PhaseState(
                    type=GamePhase.IDLE, started_at_session_ms=0, ends_at_session_ms=None
                ),
                "started_at_ms": self.clock.now_ms(),
                "round_ends_at_session_ms": None,
                "result": None,
                "players": self._init_players(self.session.config),
                "revision": self.session.revision + 1,
            }
        )
        self._emit(GameReset(0))
        return self._drain()

    def confirm_finish(self) -> tuple[DomainEvent, ...]:
        """Host confirms the finish (build B only, and only during GREEN)."""
        if not self.rules.supports_manual_finish:
            raise UnsupportedOperationError("Manual finish is not supported in this game mode")
        now = self._session_now_ms()
        self._advance(now)
        if self.current_phase != GamePhase.GREEN:
            raise InvalidPhaseError(
                f"Finish can only be confirmed during GREEN, current phase is {self.current_phase}"
            )
        winner_id: Identifier | None = None
        if len(self.session.players) == 1:
            winner_id = self.session.players[0].player_id
            self._set_status(winner_id, PlayerStatus.FINISHED, now)
        self._finish(RoundEndReason.WINNER, now, winner_id=winner_id)
        return self._drain()

    def bind_track(self, player_id: Identifier, track_id: Identifier) -> tuple[DomainEvent, ...]:
        """Associate a session-local track with a participant (the coordinator owns the policy)."""
        if self.current_phase not in RUNNING_PHASES:
            raise InvalidPhaseError("Tracks can only be bound while a round is running")
        if all(p.player_id != player_id for p in self.session.players):
            raise InvalidRosterError(f"Unknown player: {player_id}")
        if any(p.track_id == track_id and p.player_id != player_id for p in self.session.players):
            raise InvalidRosterError(f"Track {track_id} is already bound to another player")
        self._replace_player(player_id, self._session_now_ms(), track_id=track_id)
        return self._drain()

    def process_observation(self, observation: MotionObservation) -> tuple[DomainEvent, ...]:
        return self.process_observations((observation,))

    def process_observations(
        self, observations: Iterable[MotionObservation]
    ) -> tuple[DomainEvent, ...]:
        """Process a batch in a deterministic order: session time, track ID, observation ID."""
        self._advance(self._session_now_ms())
        ordered = sorted(
            observations,
            key=lambda o: (o.session_time_ms, o.track_id or "", o.observation_id),
        )
        for observation in ordered:
            self._observe(observation)
        return self._drain()

    # ---------------------------------------------------------------- internals

    def _session_now_ms(self) -> int:
        return self.clock.now_ms() - self.session.started_at_ms

    def _emit(self, event: DomainEvent) -> None:
        self._outbox.append(event)

    def _drain(self) -> tuple[DomainEvent, ...]:
        events, self._outbox = tuple(self._outbox), []
        return events

    def _require_phase(self, expected: GamePhase) -> None:
        if self.current_phase != expected:
            raise InvalidPhaseError(
                f"Operation requires phase {expected}, current phase is {self.current_phase}"
            )

    def _init_players(
        self, config: GameConfig, roster: Sequence[Identifier] | None = None
    ) -> tuple[PlayerState, ...]:
        if roster is None:
            ids = [str(i) for i in range(1, config.player_count + 1)]
        else:
            ids = list(roster)
            if len(ids) != config.player_count:
                raise InvalidRosterError(
                    f"Roster has {len(ids)} players, config requires {config.player_count}"
                )
            if len(set(ids)) != len(ids) or any(not i.strip() for i in ids):
                raise InvalidRosterError("Player IDs must be unique and non-blank")
        return tuple(PlayerState(id=player_id, status=PlayerStatus.ACTIVE) for player_id in ids)

    def _phase_duration_ms(self, phase: GamePhase) -> int | None:
        config = self.session.config
        match phase:
            case GamePhase.COUNTDOWN:
                return config.countdown_ms
            case GamePhase.GREEN:
                return self.timing.get_random_duration(config.green_min_ms, config.green_max_ms)
            case GamePhase.RED_GRACE:
                return config.red_grace_ms
            case GamePhase.RED:
                return self.timing.get_random_duration(config.red_min_ms, config.red_max_ms)
            case _:
                return None

    def _enter(self, phase: GamePhase, at_ms: int) -> None:
        self.state_machine.transition(self.current_phase, phase)
        duration_ms = self._phase_duration_ms(phase)
        update: dict[str, object] = {}
        if phase == GamePhase.GREEN and self.session.round_ends_at_session_ms is None:
            # The round timeout and source-loss watchdog start at the first GREEN.
            update["round_ends_at_session_ms"] = at_ms + self.session.config.round_timeout_ms
            self._last_valid_ms = at_ms
        new_phase = PhaseState(
            type=phase,
            started_at_session_ms=at_ms,
            ends_at_session_ms=(
                None if duration_ms is None else self.timing.get_deadline(at_ms, duration_ms)
            ),
        )
        self.session = self.session.model_copy(
            update={**update, "phase": new_phase, "revision": self.session.revision + 1}
        )
        self._emit(PhaseChanged(at_ms, new_phase))

    def _finish(
        self, reason: RoundEndReason, at_ms: int, winner_id: Identifier | None = None
    ) -> None:
        self.state_machine.transition(self.current_phase, GamePhase.FINISHED)
        result = RoundResult(reason=reason, winner_id=winner_id, finished_at_session_ms=at_ms)
        self._last_valid_ms = None
        self.session = self.session.model_copy(
            update={
                "phase": PhaseState(
                    type=GamePhase.FINISHED, started_at_session_ms=at_ms, ends_at_session_ms=None
                ),
                "round_ends_at_session_ms": None,
                "result": result,
                "revision": self.session.revision + 1,
            }
        )
        self._emit(RoundFinished(at_ms, result))

    def _advance(self, now_ms: int) -> None:
        """Process every due deadline in chronological order (phase starts at the deadline)."""
        while self.current_phase in RUNNING_PHASES:
            session = self.session
            candidates: list[tuple[int, int]] = []  # (deadline, priority)
            if session.round_ends_at_session_ms is not None:
                candidates.append((session.round_ends_at_session_ms, 0))
            if self._last_valid_ms is not None:
                candidates.append((self._last_valid_ms + session.config.unknown_abort_ms, 1))
            if session.phase.ends_at_session_ms is not None:
                candidates.append((session.phase.ends_at_session_ms, 2))
            if not candidates:
                return
            deadline, priority = min(candidates)
            if not self.timing.is_expired(now_ms, deadline):
                return
            if priority == 0:
                self._finish(RoundEndReason.TIMEOUT, deadline)
            elif priority == 1:
                self._finish(RoundEndReason.SOURCE_UNAVAILABLE, deadline)
            else:
                self._enter(_NEXT_PHASE[self.current_phase], deadline)

    def _observe(self, observation: MotionObservation) -> None:
        session = self.session
        if self.current_phase not in RUNNING_PHASES:
            return
        if observation.session_id != session.session_id:
            return
        now_ms = self._session_now_ms()
        if observation.session_time_ms > now_ms:
            return  # from the future
        if now_ms - observation.session_time_ms > session.config.observation_max_age_ms:
            return  # stale
        if observation.session_time_ms < session.phase.started_at_session_ms:
            return  # belongs to an earlier phase: no retroactive effect
        at_ms = observation.session_time_ms

        if (
            observation.quality == ObservationQuality.VALID
            and observation.motion != MotionState.UNKNOWN
            and self._last_valid_ms is not None
        ):
            self._last_valid_ms = max(self._last_valid_ms, at_ms)

        verdict = self.rules.evaluate(session, observation)
        if verdict.player_id is not None:
            self._replace_player(
                verdict.player_id,
                at_ms,
                motion=observation.motion,
                quality=observation.quality,
                position=observation.position,
                zone_id=observation.zone_id,
            )
        if verdict.violation:
            self._emit(ViolationDetected(at_ms, verdict.player_id, observation.observation_id))
            if verdict.player_id is not None:
                self._set_status(verdict.player_id, PlayerStatus.ELIMINATED, at_ms)
            reason = self.rules.round_end_after_violation(self.session)
            if reason is not None:
                self._finish(reason, at_ms)
        elif verdict.finish and verdict.player_id is not None:
            self._set_status(verdict.player_id, PlayerStatus.FINISHED, at_ms)
            self._finish(RoundEndReason.WINNER, at_ms, winner_id=verdict.player_id)

    def _set_status(self, player_id: Identifier, status: PlayerStatus, at_ms: int) -> None:
        self._replace_player(player_id, at_ms, status=status)

    def _replace_player(self, player_id: Identifier, at_ms: int, **changes: object) -> None:
        """Update one player; emits PlayerUpdated and bumps the revision only on real change."""
        for index, player in enumerate(self.session.players):
            if player.player_id != player_id:
                continue
            updated = player.model_copy(update=changes)
            if updated == player:
                return
            players = (*self.session.players[:index], updated, *self.session.players[index + 1 :])
            self.session = self.session.model_copy(
                update={"players": players, "revision": self.session.revision + 1}
            )
            self._emit(PlayerUpdated(at_ms, updated))
            return
