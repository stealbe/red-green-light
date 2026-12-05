"""Observation replay source.

Plays back a vetted, server-side scenario of *normalized observations* (not CSI) at 1x speed,
mapping recorded relative times onto the session clock. It is an ordinary provider: it knows
nothing about the coordinator or the game engine, and they know nothing about it.

Scenario directory (``<scenarios_dir>/<scenario-id>/``)::

    scenario.json       manifest (ScenarioManifest)
    observations.jsonl  one ReplayRecord per line, ``tMs`` non-decreasing
"""

import asyncio
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import ValidationError, model_validator
from rlgl_core.contracts.base import (
    Confidence,
    ContractModel,
    DurationMs,
    Identifier,
    TimestampMs,
)
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    GameMode,
    MotionState,
    ObservationQuality,
    ObservationScope,
    RoundEndReason,
    SourceMode,
)
from rlgl_core.contracts.geometry import Position2D
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.sources import SessionContext, SourceCapabilities, SourceConfig

from providers.base import DatasetInfo, RoundProfile, SourceError, unix_ms

log = logging.getLogger("rlgl.replay")

REPLAY_SOURCE_ID = "replay-1"
MANIFEST_FILE = "scenario.json"
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 200_000
_SCENARIO_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


class ReplayRecord(ContractModel):
    """One recorded observation. Session/source/sequence are assigned at playback."""

    t_ms: TimestampMs
    scope: ObservationScope
    track_id: Identifier | None = None
    motion: MotionState
    quality: ObservationQuality
    confidence: Confidence | None = None
    position: Position2D | None = None
    zone_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if (self.scope == ObservationScope.PERSON) != (self.track_id is not None):
            raise ValueError("Person scope requires trackId; zone scope forbids it")
        return self


class Provenance(ContractModel):
    kind: Literal["scripted", "recorded"]
    note: str = ""


class ExpectedResult(ContractModel):
    """What a correct run produces with ``recommendedConfig`` (used by tests and QA)."""

    reason: RoundEndReason
    winner_id: Identifier | None = None


class ScenarioManifest(ContractModel):
    schema_version: Literal[1] = 1
    scenario_id: Identifier
    description: str = ""
    game_mode: GameMode
    duration_ms: DurationMs
    observation_file: str = "observations.jsonl"
    track_ids: tuple[Identifier, ...] = ()
    provenance: Provenance
    recommended_config: dict[str, Any] = {}
    expected: ExpectedResult | None = None

    @model_validator(mode="after")
    def validate_manifest(self) -> Self:
        if Path(self.observation_file).name != self.observation_file or not (
            self.observation_file.endswith(".jsonl")
        ):
            raise ValueError("observationFile must be a plain .jsonl file name")
        if "sourceMode" in self.recommended_config or "source_mode" in self.recommended_config:
            raise ValueError("recommendedConfig must not select a source mode")
        GameConfig.model_validate({"gameMode": self.game_mode.value, **self.recommended_config})
        return self


@dataclass(frozen=True, slots=True)
class LoadedScenario:
    manifest: ScenarioManifest
    records: tuple[ReplayRecord, ...]


def _invalid(dataset: str, message: str) -> SourceError:
    return SourceError(503, "INVALID_DATASET", f"Dataset '{dataset}' is invalid: {message}")


def _first_error(exc: ValidationError) -> str:
    error = exc.errors()[0]
    location = ".".join(str(part) for part in error["loc"])
    return f"{location}: {error['msg']}" if location else str(error["msg"])


class ScenarioCatalog:
    """Allowlisted scenarios under one root directory. IDs never become arbitrary paths."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def list(self) -> list[DatasetInfo]:
        if not self._root.is_dir():
            return []
        infos: list[DatasetInfo] = []
        for child in sorted(self._root.iterdir()):
            if not child.is_dir() or not _SCENARIO_ID.fullmatch(child.name):
                continue
            try:
                manifest = self._read_manifest(self._dataset_dir(child.name), child.name)
            except SourceError as exc:
                log.warning("Skipping scenario %s: %s", child.name, exc.message)
                continue
            infos.append(
                DatasetInfo(
                    dataset_id=manifest.scenario_id,
                    description=manifest.description,
                    game_mode=manifest.game_mode,
                    duration_ms=manifest.duration_ms,
                    kind=manifest.provenance.kind,
                    recommended_config=manifest.recommended_config,
                )
            )
        return infos

    def load(self, dataset_id: str) -> LoadedScenario:
        directory = self._dataset_dir(dataset_id)
        manifest = self._read_manifest(directory, dataset_id)
        return LoadedScenario(manifest, self._read_records(directory, manifest))

    def _dataset_dir(self, dataset_id: str) -> Path:
        if not _SCENARIO_ID.fullmatch(dataset_id):
            raise SourceError(404, "UNKNOWN_DATASET", f"Unknown dataset: {dataset_id}")
        root = self._root.resolve()
        directory = (root / dataset_id).resolve()
        if directory.parent != root or not directory.is_dir():
            raise SourceError(404, "UNKNOWN_DATASET", f"Unknown dataset: {dataset_id}")
        return directory

    @staticmethod
    def _file_in(directory: Path, name: str, dataset_id: str) -> Path:
        path = (directory / name).resolve()
        if path.parent != directory or not path.is_file():
            raise _invalid(dataset_id, f"missing file {name}")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise _invalid(dataset_id, f"{name} is larger than {MAX_FILE_BYTES} bytes")
        return path

    def _read_manifest(self, directory: Path, dataset_id: str) -> ScenarioManifest:
        path = self._file_in(directory, MANIFEST_FILE, dataset_id)
        try:
            manifest = ScenarioManifest.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            raise _invalid(dataset_id, f"cannot read {MANIFEST_FILE}") from exc
        except ValidationError as exc:
            raise _invalid(dataset_id, f"{MANIFEST_FILE} {_first_error(exc)}") from exc
        if manifest.scenario_id != directory.name:
            raise _invalid(dataset_id, "scenarioId does not match the directory name")
        return manifest

    def _read_records(
        self, directory: Path, manifest: ScenarioManifest
    ) -> tuple[ReplayRecord, ...]:
        dataset_id = manifest.scenario_id
        path = self._file_in(directory, manifest.observation_file, dataset_id)
        records: list[ReplayRecord] = []
        previous_ms = 0
        try:
            with path.open(encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, start=1):
                    if not line.strip():
                        continue
                    where = f"{manifest.observation_file}:{line_number}"
                    try:
                        record = ReplayRecord.model_validate_json(line)
                    except ValidationError as exc:
                        raise _invalid(dataset_id, f"{where} {_first_error(exc)}") from exc
                    if record.t_ms < previous_ms:
                        raise _invalid(dataset_id, f"{where} tMs goes backwards")
                    if record.t_ms > manifest.duration_ms:
                        raise _invalid(dataset_id, f"{where} tMs exceeds durationMs")
                    if (
                        manifest.track_ids
                        and record.track_id is not None
                        and record.track_id not in manifest.track_ids
                    ):
                        raise _invalid(dataset_id, f"{where} undeclared track {record.track_id}")
                    previous_ms = record.t_ms
                    records.append(record)
                    if len(records) > MAX_RECORDS:
                        raise _invalid(dataset_id, f"more than {MAX_RECORDS} records")
        except (OSError, UnicodeDecodeError) as exc:
            raise _invalid(dataset_id, f"cannot read {manifest.observation_file}") from exc
        return tuple(records)


class ReplayProvider:
    """Plays a scenario at 1x on the session clock; EOF ends the stream (source end)."""

    def __init__(
        self,
        catalog: ScenarioCatalog,
        *,
        session_time_ms: Callable[[], int],
        poll_s: float = 0.01,
        sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
        timestamp_ms: Callable[[], int] = unix_ms,
    ) -> None:
        self._catalog = catalog
        self._session_time_ms = session_time_ms
        self._poll_s = poll_s
        self._sleep = sleep
        self._timestamp_ms = timestamp_ms
        self._scenario: LoadedScenario | None = None

    @property
    def source_id(self) -> str:
        return REPLAY_SOURCE_ID

    @property
    def capabilities(self) -> SourceCapabilities:
        """Derived from the data: what the recording actually contains."""
        records = self._scenario.records if self._scenario else ()
        person = any(r.scope == ObservationScope.PERSON for r in records)
        return SourceCapabilities(
            supports_csi=False,
            supports_zone_motion=any(r.scope == ObservationScope.ZONE for r in records),
            supports_person_motion=person,
            supports_tracking=person,
            supports_position=any(r.position is not None for r in records),
        )

    @property
    def manifest(self) -> ScenarioManifest | None:
        return self._scenario.manifest if self._scenario else None

    def describe(self) -> str:
        if self._scenario is None:
            return "observation replay"
        manifest = self._scenario.manifest
        return (
            f"observation replay '{manifest.scenario_id}' ({manifest.provenance.kind}); "
            "normalized observations, not CSI"
        )

    def prepare(self, profile: RoundProfile) -> None:
        """Recordings are fixed; nothing to adapt per round."""

    def track_ids(self, count: int) -> list[str]:
        """Declared mapping: the scenario states which tracks are the participants."""
        declared = self._scenario.manifest.track_ids if self._scenario else ()
        if len(declared) < count:
            raise SourceError(
                409,
                "IDENTITY_UNVERIFIED",
                f"The scenario declares {len(declared)} tracks but {count} are required.",
            )
        return list(declared[:count])

    async def open(self, config: SourceConfig) -> None:
        if config.mode != SourceMode.REPLAY:
            raise ValueError("ReplayProvider only supports replay mode")
        dataset_id = config.dataset_id or config.scenario_id
        if dataset_id is None:
            raise SourceError(400, "DATASET_REQUIRED", "Replay needs a datasetId.")
        self._scenario = await asyncio.to_thread(self._catalog.load, dataset_id)

    async def calibrate(self) -> None:
        if self._scenario is None:
            raise RuntimeError("Source is not open")

    async def stream(self, context: SessionContext) -> AsyncIterator[MotionObservation]:
        if self._scenario is None:
            raise RuntimeError("Source is not open")
        for sequence, record in enumerate(self._scenario.records, start=1):
            while (now_ms := self._session_time_ms()) < record.t_ms:
                await self._sleep(min(self._poll_s, (record.t_ms - now_ms) / 1000))
            yield self._to_observation(record, context, sequence)

    async def close(self) -> None:
        self._scenario = None

    def _to_observation(
        self, record: ReplayRecord, context: SessionContext, sequence: int
    ) -> MotionObservation:
        return MotionObservation(
            observation_id=f"{REPLAY_SOURCE_ID}-g{context.generation}-{sequence}",
            session_id=context.session_id,
            source_id=REPLAY_SOURCE_ID,
            sequence=sequence,
            session_time_ms=record.t_ms,
            timestamp_ms=self._timestamp_ms(),
            scope=record.scope,
            track_id=record.track_id,
            motion=record.motion,
            confidence=record.confidence,
            quality=record.quality,
            position=record.position,
            zone_id=record.zone_id,
        )
