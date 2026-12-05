"""Provider-neutral contract between the coordinator and every observation source.

The coordinator depends only on this module: it never imports a concrete provider (mock,
replay, RF, physical). Concrete providers are built by ``providers.registry``.
"""

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from pydantic import Field
from rlgl_core.contracts.base import ContractModel, Identifier
from rlgl_core.contracts.enums import GameMode
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.sources import SessionContext, SourceCapabilities, SourceConfig


def unix_ms() -> int:
    return int(time.time() * 1000)


class SourceError(Exception):
    """A source-level failure that maps directly onto an API error (api.md)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class RoundProfile:
    """What the upcoming round needs from a source; providers may ignore it."""

    game_mode: GameMode
    player_count: int
    finish_zone_id: str


class SourceProvider(Protocol):
    """Observation provider as used by the coordinator (extends core ``ObservationProvider``)."""

    @property
    def source_id(self) -> str: ...

    @property
    def capabilities(self) -> SourceCapabilities: ...

    def describe(self) -> str:
        """Short human-readable provenance shown next to the source badge."""
        ...

    def prepare(self, profile: RoundProfile) -> None: ...

    async def open(self, config: SourceConfig) -> None: ...

    async def calibrate(self) -> None: ...

    def stream(self, context: SessionContext) -> AsyncIterator[MotionObservation]: ...

    async def close(self) -> None: ...


@runtime_checkable
class IdentityMapper(Protocol):
    """Optional: a source with a verified (declared) track -> participant mapping for mode A."""

    def track_ids(self, count: int) -> list[str]: ...


class DatasetInfo(ContractModel):
    dataset_id: Identifier
    description: str = ""
    game_mode: GameMode
    duration_ms: int = Field(ge=0)
    kind: str
    recommended_config: dict[str, Any] = Field(default_factory=dict)


class DatasetCatalog(Protocol):
    def list(self) -> list[DatasetInfo]: ...
