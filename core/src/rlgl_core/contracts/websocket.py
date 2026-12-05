from typing import Annotated, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from .api import GameSnapshot
from .base import Identifier, Sequence, TimestampMs, VersionedContract
from .events import GameStartedData, HeartbeatData, SnapshotData, SystemErrorData, ViolationData
from .game import PlayerState, RoundResult
from .hardware import DeviceStatus
from .observations import MotionObservation
from .sources import SourceStatusPayload
from .tracking import TrackingFrame


class EventEnvelope(VersionedContract):
    sequence: Sequence
    session_id: Identifier | None = None
    timestamp_ms: TimestampMs
    session_time_ms: TimestampMs | None = None

    @model_validator(mode="after")
    def validate_context(self) -> Self:
        if (self.session_id is None) != (self.session_time_ms is None):
            raise ValueError("Session ID and time must appear together")
        return self


class SystemSnapshotEvent(EventEnvelope):
    type: Literal["system.snapshot"]
    data: SnapshotData

    @model_validator(mode="after")
    def validate_sequence(self) -> Self:
        if self.sequence != self.data.game.last_event_sequence:
            raise ValueError("Sequence mismatch")
        return self


class GameStateEvent(EventEnvelope):
    type: Literal["game.state"]
    data: GameSnapshot

    @model_validator(mode="after")
    def validate_sequence(self) -> Self:
        if self.sequence != self.data.last_event_sequence:
            raise ValueError("Sequence mismatch")
        return self


class GameStartedEvent(EventEnvelope):
    type: Literal["game.started"]
    data: GameStartedData


class GameFinishedEvent(EventEnvelope):
    type: Literal["game.finished"]
    data: RoundResult


class GameViolationEvent(EventEnvelope):
    type: Literal["game.violation"]
    data: ViolationData


class PlayerUpdatedEvent(EventEnvelope):
    type: Literal["player.updated"]
    data: PlayerState


class DetectionResultEvent(EventEnvelope):
    type: Literal["detection.result"]
    data: MotionObservation


class TrackingEvent(EventEnvelope):
    type: Literal["tracking.frame"]
    data: TrackingFrame


class SourceUpdatedEvent(EventEnvelope):
    type: Literal["source.updated"]
    data: SourceStatusPayload


class DeviceUpdatedEvent(EventEnvelope):
    type: Literal["device.updated"]
    data: DeviceStatus


class SystemErrorEvent(EventEnvelope):
    type: Literal["system.error"]
    data: SystemErrorData


class SystemHeartbeatEvent(EventEnvelope):
    type: Literal["system.heartbeat"]
    data: HeartbeatData

    @model_validator(mode="after")
    def validate_sequence(self) -> Self:
        if self.sequence != self.data.latest_sequence:
            raise ValueError("Sequence mismatch")
        return self


GameEvent = Annotated[
    SystemSnapshotEvent
    | GameStateEvent
    | GameStartedEvent
    | GameFinishedEvent
    | GameViolationEvent
    | PlayerUpdatedEvent
    | DetectionResultEvent
    | TrackingEvent
    | SourceUpdatedEvent
    | DeviceUpdatedEvent
    | SystemErrorEvent
    | SystemHeartbeatEvent,
    Field(discriminator="type"),
]

event_adapter = TypeAdapter(GameEvent)
