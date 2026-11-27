from typing import Self

from pydantic import model_validator

from .base import Confidence, ContractModel, Identifier, Sequence, TimestampMs, VersionedContract
from .enums import MotionState, ObservationQuality
from .geometry import Position2D


class TrackState(ContractModel):
    track_id: Identifier
    position: Position2D | None = None
    zone_id: Identifier | None = None
    motion: MotionState
    confidence: Confidence | None = None
    quality: ObservationQuality


class TrackingFrame(VersionedContract):
    session_id: Identifier
    source_id: Identifier
    sequence: Sequence
    session_time_ms: TimestampMs
    tracks: tuple[TrackState, ...]

    @model_validator(mode="after")
    def unique_tracks(self) -> Self:
        if len({track.track_id for track in self.tracks}) != len(self.tracks):
            raise ValueError("Duplicate trackId")
        return self
