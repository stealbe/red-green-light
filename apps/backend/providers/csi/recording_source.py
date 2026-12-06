"""Replay of a recorded CSI file. ``origin`` comes from the recording's header, never guessed."""

import asyncio
from pathlib import Path

from rlgl_core.contracts.csi import CSIOrigin
from rlgl_core.contracts.sources import SourceConfig
from rlgl_core.csi.recording import RecordingError, open_recording

from providers.base import SourceError
from providers.csi.frames import QueuedFrameProvider


class RecordingCsiProvider(QueuedFrameProvider):
    """Paced by the device timestamps (``speed=0`` plays as fast as possible, for tests)."""

    kind = "recording"

    def __init__(self, path: Path, *, speed: float = 1.0, source_id: str = "csi-replay-1") -> None:
        super().__init__(source_id=source_id)
        self._path = path
        self._speed = speed
        self._origin = CSIOrigin.MEASURED
        self._task: asyncio.Task[None] | None = None
        self.error: str | None = None

    @property
    def origin(self) -> CSIOrigin:  # type: ignore[override]
        return self._origin

    def describe(self) -> str:
        return f"CSI recording {self._path.name} ({self._origin.value})"

    async def open(self, config: SourceConfig) -> None:
        try:  # fail at open(), with a clear error, not in the middle of a round
            self._origin = open_recording(self._path).header.origin
        except (OSError, RecordingError) as exc:
            raise SourceError(
                503, "INVALID_RECORDING", f"CSI recording is unusable: {exc}"
            ) from exc
        await super().open(config)

    async def _start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="csi-recording")

    async def _stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _wait_for_room(self) -> None:
        while self._queue.full():
            await asyncio.sleep(0.005)

    async def _run(self) -> None:
        previous: int | None = None
        try:
            for frame in open_recording(self._path).frames:
                stamp = frame.device_timestamp_us
                if self._speed > 0 and stamp is not None and previous is not None:
                    gap = (stamp - previous) / 1_000_000 / self._speed
                    if 0 < gap < 5:
                        await asyncio.sleep(gap)
                elif self._speed <= 0:
                    await asyncio.sleep(0)
                previous = stamp
                await self._wait_for_room()  # a replay must not lose frames to a slow consumer
                self._accept(frame)
            await self._wait_for_room()
        except RecordingError as exc:
            self.error = str(exc)
        finally:
            self._finish()
