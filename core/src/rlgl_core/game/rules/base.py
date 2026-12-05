from abc import ABC, abstractmethod
from dataclasses import dataclass

from rlgl_core.contracts.base import Identifier
from rlgl_core.contracts.enums import GamePhase, MotionState, ObservationQuality, RoundEndReason
from rlgl_core.contracts.game import GameSession
from rlgl_core.contracts.observations import MotionObservation


@dataclass(frozen=True, slots=True)
class Verdict:
    """Mode-specific interpretation of one admitted observation.

    ``player_id`` is the participant the observation is about (None if anonymous or
    unattributable). ``violation`` and ``finish`` are mutually exclusive in practice
    because they depend on different phases.
    """

    player_id: Identifier | None = None
    violation: bool = False
    finish: bool = False


def is_decisive(observation: MotionObservation) -> bool:
    """Only a VALID observation can be evidence; UNKNOWN/uncertain never penalizes."""
    return observation.quality == ObservationQuality.VALID


def is_red_move(session: GameSession, observation: MotionObservation) -> bool:
    return (
        session.phase.type == GamePhase.RED
        and is_decisive(observation)
        and observation.motion == MotionState.MOVE
    )


class RuleSet(ABC):
    """Capability-dependent rules shared by the common engine (A and B)."""

    supports_manual_finish: bool = False

    @abstractmethod
    def evaluate(self, session: GameSession, observation: MotionObservation) -> Verdict: ...

    @abstractmethod
    def round_end_after_violation(self, session: GameSession) -> RoundEndReason | None:
        """Called after the violator is eliminated; None means the round continues."""
