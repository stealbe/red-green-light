from rlgl_core.contracts.base import Identifier
from rlgl_core.contracts.enums import GamePhase, PlayerStatus, GameMode, RoundEndReason, SourceMode, ObservationScope
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.game import PlayerState, GameSession, RoundResult, PhaseState
from rlgl_core.game.state_machine import StateMachine
from rlgl_core.game.clock import SystemClock, ManualClock, Clock
from rlgl_core.game.timing import Timing


class GameEngine:
    def _session_now_ms(self) -> int:
        return self.clock.now_ms() - self.session.started_at_ms

    @property
    def current_phase(self) -> GamePhase:
        return self.session.phase.type

    def __init__(self, id: Identifier, config: GameConfig | None = None, clock: Clock | None = None) -> None:
        self.state_machine = StateMachine()
        self.clock = clock if clock is not None else SystemClock()
        game_config = config if config is not None else GameConfig()
        self.timing = Timing(seed=game_config.seed)
        players = self._init_players(game_config)
        self.session = GameSession(
            session_id=id,
            config=game_config,
            phase=PhaseState(
                type=GamePhase.IDLE,
                started_at_session_ms=0,
                ends_at_session_ms=None
            ),
            started_at_ms=self.clock.now_ms(),
            players=players
        )

    def start(self) -> None:
        self.state_machine.transition(self.current_phase, GamePhase.COUNTDOWN)

        self.session = self.session.model_copy(
            update={
                "started_at_ms": self.clock.now_ms(),
                "round_ends_at_session_ms": self.session.config.round_timeout_ms,
                "players": self._init_players(self.session.config),
                "result": None
            }
        )

        self._transition(GamePhase.COUNTDOWN)

    def pause(self): ...

    def resume(self): ...

    def stop(self, reason: RoundEndReason = RoundEndReason.STOPPED, winner_id: Identifier | None = None):
        now_ms = self._session_now_ms()
        self.state_machine.transition(self.current_phase, GamePhase.FINISHED)
        self.session = self.session.model_copy(
            update={
                "phase": PhaseState(
                    type=GamePhase.FINISHED,
                    started_at_session_ms=now_ms,
                    ends_at_session_ms=None,
                ),
                "round_ends_at_session_ms": None,
                "result": RoundResult(
                    reason=reason,
                    winner_id=winner_id,
                    finished_at_session_ms=now_ms
                ),
                "revision": self.session.revision + 1
            }
        )

    def reset(self):
        self.state_machine.transition(self.current_phase, GamePhase.IDLE)
        self.session = self.session.model_copy(
            update={
                "phase": PhaseState(
                    type=GamePhase.IDLE,
                    started_at_session_ms=0,
                    ends_at_session_ms=None,
                ),
                "started_at_ms": self.clock.now_ms(),
                "round_ends_at_session_ms": None,
                "result": None,
                "players": self._init_players(self.session.config),
                "revision": self.session.revision + 1
            }
        )

    def _init_players(self, config: GameConfig) -> tuple[PlayerState, ...]:
        return tuple(
            PlayerState(
                id=str(i),
                status=PlayerStatus.ACTIVE
            )
            for i in range(1, config.player_count + 1)
        )

    def tick(self) -> None:
        if self.current_phase in (GamePhase.IDLE, GamePhase.FINISHED):
            return

        now_ms = self._session_now_ms()

        if (self.session.round_ends_at_session_ms is not None and self.timing.is_expired(now_ms, self.session.round_ends_at_session_ms)):
            self.stop(reason=RoundEndReason.TIMEOUT)
            return
        if self.session.phase.ends_at_session_ms is not None and self.timing.is_expired(now_ms, self.session.phase.ends_at_session_ms):
            if self.current_phase == GamePhase.COUNTDOWN:
                self._transition(GamePhase.GREEN)
            elif self.current_phase == GamePhase.GREEN:
                self._transition(GamePhase.RED_GRACE)
            elif self.current_phase == GamePhase.RED_GRACE:
                self._transition(GamePhase.RED)
            elif self.current_phase == GamePhase.RED:
                self._transition(GamePhase.GREEN)

    def get_state(self) -> GameSession:
        return self.session

    def get_active_players(self) -> tuple[PlayerState, ...]:
        return tuple(
            player for player in self.session.players
            if player.status == PlayerStatus.ACTIVE
        )

    def _transition(self, new_phase: GamePhase) -> None:
        try:
            self.state_machine.transition(self.current_phase, new_phase)

            config = self.session.config
            now_ms = self._session_now_ms()
            duration_ms: int | None = None

            if new_phase == GamePhase.COUNTDOWN:
                duration_ms = config.countdown_ms
            elif new_phase == GamePhase.GREEN:
                duration_ms = self.timing.get_random_duration(
                    config.green_min_ms, config.green_max_ms
                )
            elif new_phase == GamePhase.RED_GRACE:
                duration_ms = config.red_grace_ms
            elif new_phase == GamePhase.RED:
                duration_ms = self.timing.get_random_duration(
                    config.red_min_ms, config.red_max_ms
                )

            phase = PhaseState(
                type=new_phase,
                started_at_session_ms=now_ms,
                ends_at_session_ms=(
                    self.timing.get_deadline(now_ms, duration_ms)
                    if duration_ms is not None
                    else None
                )
            )

            self.session = self.session.model_copy(
                update={
                    "phase": phase,
                    "revision": self.session.revision + 1
                }
            )
        except ValueError as e:
            raise ValueError(
                f"Invalid transition from {self.current_phase} to {new_phase}: {e}")

    def process_observation(self, observation): ...
