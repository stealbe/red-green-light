from enum import StrEnum
from typing import Literal, Self

from pydantic import model_validator

from .base import ContractModel, DurationMs, Identifier, Sequence, VersionedContract
from .enums import GamePhase


class LightState(StrEnum):
    OFF = "off"
    GREEN = "green"
    RED = "red"


class SoundCue(StrEnum):
    NONE = "none"
    GREEN = "green"
    RED = "red"
    VIOLATION = "violation"
    FINISH = "finish"


class DeviceDisplay(ContractModel):
    light: LightState
    phase: GamePhase
    remaining_ms: DurationMs | None = None
    sound_cue: SoundCue = SoundCue.NONE
    message: str | None = None
    winner_id: Identifier | None = None


class DeviceCommand(VersionedContract):
    command_id: Identifier
    session_id: Identifier | None = None
    sequence: Sequence
    type: Literal["display.set", "device.reset"]
    data: DeviceDisplay | None = None

    @model_validator(mode="after")
    def validate_payload(self) -> Self:
        if (self.type == "display.set") != (self.data is not None):
            raise ValueError("display.set requires data; device.reset forbids it")
        return self


class DeviceAck(VersionedContract):
    command_id: Identifier
    sequence: Sequence
    status: Literal["applied", "rejected", "error"]
    error_code: str | None = None


class DeviceStatus(ContractModel):
    connected: bool
    display: DeviceDisplay | None = None
    error_code: str | None = None
