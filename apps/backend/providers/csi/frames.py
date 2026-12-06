"""Common base of the CSI frame providers (serial, UDP, simulator, recording replay).

They all implement the core ``CSIProvider`` contract and yield the same ``CSIFrame``; none of them
knows about detection, the coordinator or the game engine.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from rlgl_core.contracts.csi import CSIFrame, CSIOrigin
from rlgl_core.contracts.sources import SessionContext, SourceCapabilities, SourceConfig

from providers.base import unix_ms

log = logging.getLogger("rlgl.csi")

QUEUE_SIZE = 2000  # 20 s at 100 Hz: a slow consumer loses the oldest frames, never blocks the radio


@dataclass(slots=True)
class FrameStats:
    received: int = 0
    lost: int = 0  # sequence gaps: frames the device sent that never arrived
    duplicates: int = 0
    resets: int = 0  # sequence went backwards: the device rebooted or frames were reordered
    dropped: int = 0  # discarded here because the consumer was too slow
    bad: int = 0  # bytes / datagrams that were not a valid frame


class QueuedFrameProvider:
    """Frames are pushed by a transport (thread, datagram handler, task) and pulled by ``stream``."""

    kind = "csi"
    origin: CSIOrigin = CSIOrigin.MEASURED

    def __init__(
        self,
        *,
        source_id: str,
        host_clock_ms: Callable[[], int] = unix_ms,
        queue_size: int = QUEUE_SIZE,
    ) -> None:
        self._source_id = source_id
        self._clock = host_clock_ms
        self._queue_size = queue_size
        self._queue: asyncio.Queue[CSIFrame | None] = asyncio.Queue(queue_size)
        self._last_sequence: int | None = None
        self._open = False
        self.stats = FrameStats()

    @property
    def source_id(self) -> str:
        return self._source_id

    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(supports_csi=True, supports_zone_motion=False)

    def describe(self) -> str:
        return f"CSI {self.kind} ({self.origin.value})"

    def host_now_ms(self) -> int:
        return self._clock()

    # -- CSIProvider -------------------------------------------------------------------------

    async def open(self, config: SourceConfig) -> None:
        if self._open:
            return
        self._queue = asyncio.Queue(self._queue_size)
        self._last_sequence = None
        self.stats = FrameStats()
        await self._start()
        self._open = True

    async def calibrate(self) -> None:
        if not self._open:
            raise RuntimeError("Source is not open")

    async def stream(self, context: SessionContext) -> AsyncIterator[CSIFrame]:
        if not self._open:
            raise RuntimeError("Source is not open")
        while True:
            frame = await self._queue.get()
            if frame is None:
                return
            yield frame

    async def close(self) -> None:
        if not self._open:
            return
        self._open = False
        await self._stop()
        self._finish()

    # -- for subclasses ------------------------------------------------------------------------

    async def _start(self) -> None:
        raise NotImplementedError

    async def _stop(self) -> None:
        raise NotImplementedError

    def _finish(self) -> None:
        """Tell ``stream`` there is nothing more (end of recording, or closing)."""
        while True:
            try:
                self._queue.put_nowait(None)
                return
            except asyncio.QueueFull:
                self._queue.get_nowait()

    def _accept(self, frame: CSIFrame) -> None:
        """Account for sequence gaps and queue the frame. Must run on the event loop."""
        stats = self.stats
        stats.received += 1
        if self._last_sequence is not None:
            delta = (frame.sequence - self._last_sequence) & 0xFFFFFFFF
            if delta == 0:
                stats.duplicates += 1
                return
            if delta >= 2**31:
                stats.resets += 1
            else:
                stats.lost += delta - 1
        self._last_sequence = frame.sequence
        if self._queue.full():
            self._queue.get_nowait()
            stats.dropped += 1
        self._queue.put_nowait(frame)
