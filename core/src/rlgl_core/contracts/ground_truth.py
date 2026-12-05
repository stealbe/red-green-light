from typing import Self

from pydantic import model_validator

from .base import ContractModel, Identifier, TimestampMs, VersionedContract
from .enums import MotionState
from .geometry import Position2D


class GroundTruthParticipant(ContractModel):
    truth_id: Identifier
    position: Position2D
    motion: MotionState


class GroundTruthFrame(VersionedContract):
    scenario_id: Identifier
    session_time_ms: TimestampMs
    participants: tuple[GroundTruthParticipant, ...]

    @model_validator(mode="after")
    def unique_truth_ids(self) -> Self:
        if len({p.truth_id for p in self.participants}) != len(self.participants):
            raise ValueError("Duplicate truthId")
        return self
