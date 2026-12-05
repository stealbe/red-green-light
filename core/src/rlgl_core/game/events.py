"""Domain events emitted by the game engine.

The engine knows nothing about sequence numbers, wall-clock timestamps or the wire
envelope; the coordinator wraps these events after a successful commit.
"""

from dataclasses import dataclass

from rlgl_core.contracts.base import Identifier
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.game import PhaseState, PlayerState, RoundResult


@dataclass(frozen=True, slots=True)
class DomainEvent:
    session_time_ms: int


@dataclass(frozen=True, slots=True)
class GameStarted(DomainEvent):
    session_id: Identifier
    config: GameConfig


@dataclass(frozen=True, slots=True)
class PhaseChanged(DomainEvent):
    phase: PhaseState


@dataclass(frozen=True, slots=True)
class PlayerUpdated(DomainEvent):
    player: PlayerState


@dataclass(frozen=True, slots=True)
class ViolationDetected(DomainEvent):
    """A confirmed RED violation. ``player_id`` is None for anonymous zone motion."""

    player_id: Identifier | None
    observation_id: Identifier


@dataclass(frozen=True, slots=True)
class RoundFinished(DomainEvent):
    result: RoundResult


@dataclass(frozen=True, slots=True)
class GameReset(DomainEvent):
    pass
