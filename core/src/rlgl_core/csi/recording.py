"""Recording and playback of CSI frames (JSON lines).

    line 1   header   {"type":"header","format":"rlgl-csi-recording","version":1,"origin":...}
    line 2.. frame    {"type":"frame", ...CSIFrame (camelCase, iq as base64)}

Measured and synthetic data are kept apart three ways: the header names the origin, every frame
carries its own origin and must match it, and ``RecordingStore`` keeps them in different
directories (``measured/`` and ``synthetic/``) and refuses to cross them. Reading a file whose
location, header and frames disagree is an error, never a silent mix.
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import IO, Literal, Self

from pydantic import ValidationError

from rlgl_core.contracts.base import ContractModel
from rlgl_core.contracts.csi import CSIFrame, CSIOrigin

FORMAT = "rlgl-csi-recording"
VERSION = 1
MAX_FRAMES = 1_000_000
_ORIGIN_DIRS = {origin.value for origin in CSIOrigin}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.jsonl")


class RecordingError(ValueError):
    pass


class RecordingHeader(ContractModel):
    type: Literal["header"] = "header"
    format: Literal["rlgl-csi-recording"] = FORMAT
    version: Literal[1] = VERSION
    origin: CSIOrigin
    created_at: str
    description: str = ""
    # Free-form provenance: board, firmware version, channel, room, who recorded it.
    device: dict[str, str] = {}


def _check_location(path: Path, origin: CSIOrigin) -> None:
    parent = path.parent.name
    if parent in _ORIGIN_DIRS and parent != origin.value:
        raise RecordingError(
            f"{origin.value} data cannot live in a '{parent}' directory ({path.name})"
        )


class CsiRecordingWriter:
    def __init__(
        self,
        path: Path,
        origin: CSIOrigin,
        *,
        description: str = "",
        device: dict[str, str] | None = None,
    ) -> None:
        _check_location(path, origin)
        self.path = path
        self.origin = origin
        self._count = 0
        path.parent.mkdir(parents=True, exist_ok=True)
        self._fh: IO[str] | None = path.open("x", encoding="utf-8", newline="\n")
        header = RecordingHeader(
            origin=origin,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            description=description,
            device=device or {},
        )
        self._fh.write(header.model_dump_json(by_alias=True) + "\n")

    @property
    def frames_written(self) -> int:
        return self._count

    def write(self, frame: CSIFrame) -> None:
        if self._fh is None:
            raise RecordingError("recording is closed")
        if frame.origin != self.origin:
            raise RecordingError(
                f"refusing to write a {frame.origin.value} frame into a {self.origin.value} recording"
            )
        body = json.loads(frame.model_dump_json(by_alias=True))
        self._fh.write(json.dumps({"type": "frame", **body}, separators=(",", ":")) + "\n")
        self._count += 1

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


@dataclass(frozen=True, slots=True)
class OpenedRecording:
    header: RecordingHeader
    frames: Iterator[CSIFrame]


def open_recording(path: Path) -> OpenedRecording:
    """Validate the header (and location) now; frames are validated lazily as they are read."""
    fh = path.open("r", encoding="utf-8")
    try:
        first = fh.readline()
        header = RecordingHeader.model_validate_json(first)
    except (ValidationError, ValueError) as exc:
        fh.close()
        raise RecordingError(f"{path.name}: invalid header: {exc}") from exc
    try:
        _check_location(path, header.origin)
    except RecordingError:
        fh.close()
        raise
    return OpenedRecording(header, _frames(fh, header, path.name))


def _frames(fh: IO[str], header: RecordingHeader, name: str) -> Iterator[CSIFrame]:
    with fh:
        for number, line in enumerate(fh, start=2):
            if not line.strip():
                continue
            if number - 1 > MAX_FRAMES:
                raise RecordingError(f"{name}: more than {MAX_FRAMES} frames")
            try:
                data = json.loads(line)
                if data.pop("type", None) != "frame":
                    raise ValueError("not a frame record")
                frame = CSIFrame.model_validate(data)
            except (ValueError, ValidationError) as exc:
                raise RecordingError(f"{name}:{number}: invalid frame: {exc}") from exc
            if frame.origin != header.origin:
                raise RecordingError(
                    f"{name}:{number}: a {frame.origin.value} frame in a "
                    f"{header.origin.value} recording"
                )
            yield frame


class RecordingStore:
    """A directory with ``measured/`` and ``synthetic/`` subdirectories."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def directory(self, origin: CSIOrigin) -> Path:
        return self.root / origin.value

    def path_for(self, origin: CSIOrigin, name: str) -> Path:
        if not _NAME.fullmatch(name):
            raise RecordingError("recording names are letters, digits, . _ - and end in .jsonl")
        return self.directory(origin) / name

    def create(
        self,
        origin: CSIOrigin,
        name: str,
        *,
        description: str = "",
        device: dict[str, str] | None = None,
    ) -> CsiRecordingWriter:
        return CsiRecordingWriter(
            self.path_for(origin, name), origin, description=description, device=device
        )

    def open(self, origin: CSIOrigin, name: str) -> OpenedRecording:
        recording = open_recording(self.path_for(origin, name))
        if recording.header.origin != origin:  # pragma: no cover - guarded by _check_location
            raise RecordingError("origin mismatch")
        return recording

    def list(self, origin: CSIOrigin) -> list[str]:
        directory = self.directory(origin)
        if not directory.is_dir():
            return []
        return sorted(p.name for p in directory.glob("*.jsonl"))
