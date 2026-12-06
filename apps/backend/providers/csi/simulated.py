"""Synthetic CSI source. Every frame it yields has ``origin = synthetic``."""

import asyncio
import time
from collections.abc import Callable

from rlgl_core.contracts.csi import CSIOrigin
from rlgl_core.csi.simulator import SyntheticCsiGenerator

from providers.base import unix_ms
from providers.csi.frames import QueuedFrameProvider


class SimulatedCsiProvider(QueuedFrameProvider):
    kind = "simulated"
    origin = CSIOrigin.SYNTHETIC

    def __init__(
        self,
        *,
        rate_hz: float = 100.0,
        seed: int = 1,
        source_id: str = "csi-sim-1",
        host_clock_ms: Callable[[], int] = unix_ms,
    ) -> None:
        super().__init__(source_id=source_id, host_clock_ms=host_clock_ms)
        self._rate = rate_hz
        self._generator = SyntheticCsiGenerator(
            seed=seed, rate_hz=rate_hz, source_id=source_id, host_clock_ms=host_clock_ms
        )
        self._task: asyncio.Task[None] | None = None

    def describe(self) -> str:
        return "simulated CSI (SYNTHETIC, not a measurement)"

    def set_moving(self, moving: bool) -> None:
        """Script a person: the demo and tests drive this; real sources have no such switch."""
        self._generator.moving = moving

    async def _start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="csi-simulated")

    async def _stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _run(self) -> None:
        started = time.monotonic()
        produced = 0
        while True:
            due = int((time.monotonic() - started) * self._rate) - produced
            for _ in range(min(max(due, 0), 20)):  # a stalled loop must not flood
                self._accept(self._generator.next_frame())
                produced += 1
            if due > 20:
                produced += due - 20  # skip the backlog instead of bursting
            await asyncio.sleep(0.5 / self._rate)
