from typing import Literal

from .api import GameSnapshot
from .base import ContractModel, Identifier, Sequence, TimestampMs
from .config import GameConfig
from .enums import GamePhase
from .sources import SourceStatusPayload


class SnapshotData(ContractModel):
    game: GameSnapshot
    source: SourceStatusPayload


class GameStartedData(ContractModel):
    session_id: Identifier
    config: GameConfig


class ViolationData(ContractModel):
    player_id: Identifier | None = None
    phase: Literal[GamePhase.RED] = GamePhase.RED
    observation_id: Identifier


class SystemErrorData(ContractModel):
    code: Identifier
    message: str
    recoverable: bool


class HeartbeatData(ContractModel):
    server_time_ms: TimestampMs
    latest_sequence: Sequence
    health: Literal["ok", "degraded", "error"]
