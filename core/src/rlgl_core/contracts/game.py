from typing import Self

from pydantic import Field, model_validator

from .base import ContractModel, Identifier, Sequence, TimestampMs
from .config import GameConfig
from .enums import GamePhase, MotionState, ObservationQuality, PlayerStatus, RoundEndReason
from .geometry import Position2D


class PlayerState(ContractModel):
    player_id: Identifier = Field(alias="id")
    track_id: Identifier | None = None
    status: PlayerStatus = PlayerStatus.ACTIVE
    motion: MotionState = MotionState.UNKNOWN
    quality: ObservationQuality = ObservationQuality.UNAVAILABLE
    position: Position2D | None = None
    zone_id: Identifier | None = None


class RoundResult(ContractModel):
    reason: RoundEndReason
    winner_id: Identifier | None = None
    finished_at_session_ms: TimestampMs

    @model_validator(mode="after")
    def validate_winner(self) -> Self:
        if self.reason != RoundEndReason.WINNER and self.winner_id is not None:
            raise ValueError("Only a winner result may contain winnerId")
        return self


class PhaseState(ContractModel):
    @property
    def duration_ms(self) -> int | None:
        if self.ends_at_session_ms is None:
            return None
        return self.ends_at_session_ms - self.started_at_session_ms

    type: GamePhase
    started_at_session_ms: TimestampMs
    ends_at_session_ms: TimestampMs | None = None


class GameSession(ContractModel):
    session_id: Identifier
    config: GameConfig
    phase: PhaseState
    revision: Sequence = 0
    started_at_ms: TimestampMs
    round_ends_at_session_ms: TimestampMs | None = None
    players: tuple[PlayerState, ...] = ()
    result: RoundResult | None = None
