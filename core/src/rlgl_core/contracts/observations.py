from typing import Self

from pydantic import model_validator

from .base import Confidence, Identifier, Sequence, TimestampMs, VersionedContract
from .enums import MotionState, ObservationQuality, ObservationScope
from .geometry import Position2D


class MotionObservation(VersionedContract):
    observation_id: Identifier
    session_id: Identifier
    source_id: Identifier
    sequence: Sequence
    session_time_ms: TimestampMs
    timestamp_ms: TimestampMs
    scope: ObservationScope
    track_id: Identifier | None = None
    motion: MotionState
    confidence: Confidence | None = None
    quality: ObservationQuality
    position: Position2D | None = None
    zone_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if (self.scope == ObservationScope.PERSON) != (self.track_id is not None):
            raise ValueError("Person scope requires trackId; zone scope forbids it")
        return self
