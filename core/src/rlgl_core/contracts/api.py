from typing import Self

from pydantic import Field, JsonValue, model_validator

from .base import ContractModel, Identifier, Sequence, TimestampMs, VersionedContract
from .enums import GameMode, GamePhase, MotionState, SourceMode
from .game import PlayerState, RoundResult


class PlayerRegistration(ContractModel):
    id: Identifier


class StartGameRequest(ContractModel):
    players: tuple[PlayerRegistration, ...] = Field(default=(), max_length=4)

    @model_validator(mode="after")
    def unique_players(self) -> Self:
        if len({p.id for p in self.players}) != len(self.players):
            raise ValueError("Duplicate player ID")
        return self


class SourceSelection(ContractModel):
    mode: SourceMode
    source_id: Identifier | None = None
    dataset_id: Identifier | None = None
    scenario_id: Identifier | None = None


class GameSnapshot(VersionedContract):
    session_id: Identifier | None = None
    revision: Sequence = 0
    phase: GamePhase = GamePhase.IDLE
    game_mode: GameMode = GameMode.B
    source_mode: SourceMode = SourceMode.MOCK
    session_time_ms: TimestampMs | None = None
    phase_ends_at_session_ms: TimestampMs | None = None
    round_ends_at_session_ms: TimestampMs | None = None
    players: tuple[PlayerState, ...] = ()
    zone_motion: MotionState = MotionState.UNKNOWN
    result: RoundResult | None = None
    last_event_sequence: Sequence = 0

    @model_validator(mode="after")
    def validate_phase(self) -> Self:
        if self.phase == GamePhase.IDLE:
            if (
                any(
                    v is not None
                    for v in (
                        self.session_id,
                        self.session_time_ms,
                        self.phase_ends_at_session_ms,
                        self.round_ends_at_session_ms,
                        self.result,
                    )
                )
                or self.players
            ):
                raise ValueError("IDLE cannot contain an active session")
        elif self.session_id is None or self.session_time_ms is None:
            raise ValueError("Active or finished phase requires session context")
        if (self.phase == GamePhase.FINISHED) != (self.result is not None):
            raise ValueError("Only FINISHED requires a round result")
        return self


class ErrorDetail(ContractModel):
    code: Identifier
    message: str
    details: JsonValue = None


class ErrorResponse(ContractModel):
    error: ErrorDetail
