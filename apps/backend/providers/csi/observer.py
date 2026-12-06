"""Adapter: any ``CSIProvider`` + the core detector -> a ``SourceProvider`` for the coordinator.

This is the only place where frames meet detection. The frame source underneath is interchangeable
(ESP32 serial / UDP, simulator, recording, a future router), because it is injected and spoken to
only through the core ``CSIProvider`` contract.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable

from rlgl_core.contracts.csi import CSIFrame, CSIOrigin
from rlgl_core.contracts.enums import (
    MotionState,
    ObservationQuality,
    ObservationScope,
)
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.ports import CSIProvider
from rlgl_core.contracts.sources import SessionContext, SourceCapabilities, SourceConfig
from rlgl_core.detection import DetectorState, MotionPipeline

from providers.base import RoundProfile, SourceError

log = logging.getLogger("rlgl.csi.observer")

CALIBRATION_FRAMES = 150  # 1.5 s at 100 Hz, as in the browser lab
CALIBRATION_TIMEOUT_S = 15.0

_MOTION = {
    DetectorState.MOVE: (MotionState.MOVE, ObservationQuality.VALID),
    DetectorState.STILL: (MotionState.STILL, ObservationQuality.VALID),
    DetectorState.UNKNOWN: (MotionState.UNKNOWN, ObservationQuality.UNCERTAIN),
}


class CsiObservationProvider:
    def __init__(
        self,
        frames: CSIProvider,
        *,
        session_time_ms: Callable[[], int],
        source_id: str = "csi-1",
        calibration_frames: int = CALIBRATION_FRAMES,
        calibration_timeout_s: float = CALIBRATION_TIMEOUT_S,
    ) -> None:
        self._frames = frames
        self._session_time_ms = session_time_ms
        self._source_id = source_id
        self._calibration_frames = calibration_frames
        self._calibration_timeout_s = calibration_timeout_s
        self._pipeline = MotionPipeline()
        self._iterator: AsyncIterator[CSIFrame] | None = None
        self._origin: CSIOrigin | None = None

    @property
    def source_id(self) -> str:
        return self._source_id

    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(supports_csi=True, supports_zone_motion=True)

    @property
    def origin(self) -> CSIOrigin | None:
        """Origin of the frames seen so far (``None`` before the first one)."""
        return self._origin

    def describe(self) -> str:
        inner = getattr(self._frames, "describe", None)
        return inner() if callable(inner) else "CSI"

    def prepare(self, profile: RoundProfile) -> None:
        """A zone detector has nothing to prepare: it sees the room, not individual players."""

    async def open(self, config: SourceConfig) -> None:
        self._pipeline = MotionPipeline()
        await self._frames.open(config)

    async def calibrate(self) -> None:
        await self._frames.calibrate()
        self._pipeline = MotionPipeline()
        try:
            async with asyncio.timeout(self._calibration_timeout_s):
                async for frame in self._source():
                    self._note_origin(frame)
                    self._pipeline.add_calibration(frame)
                    if self._pipeline.calibration_frames >= self._calibration_frames:
                        break
                else:
                    raise SourceError(
                        503, "CALIBRATION_FAILED", "CSI source ended while calibrating."
                    )
        except TimeoutError as exc:
            raise SourceError(
                503,
                "CALIBRATION_FAILED",
                f"No CSI frames for calibration within {self._calibration_timeout_s:.0f} s.",
            ) from exc
        self._pipeline.finish_calibration()

    async def stream(self, context: SessionContext) -> AsyncIterator[MotionObservation]:
        if not self._pipeline.calibrated:
            raise RuntimeError("Source is not calibrated")
        number = 0
        async for frame in self._source():
            self._note_origin(frame)
            decision = self._pipeline.push(frame)
            if decision is None:
                continue
            number += 1
            motion, quality = _MOTION[decision.state]
            yield MotionObservation(
                observation_id=f"{self._source_id}-g{context.generation}-{number}",
                session_id=context.session_id,
                source_id=self._source_id,
                sequence=number,
                session_time_ms=max(0, self._session_time_ms()),
                timestamp_ms=frame.host_timestamp_ms,
                scope=ObservationScope.ZONE,
                motion=motion,
                quality=quality,
            )

    async def close(self) -> None:
        iterator, self._iterator = self._iterator, None
        aclose = getattr(iterator, "aclose", None)
        if aclose is not None:
            await aclose()
        await self._frames.close()

    def _source(self) -> AsyncIterator[CSIFrame]:
        if self._iterator is None:
            self._iterator = self._frames.stream(SessionContext(session_id="csi", generation=0))
        return self._iterator

    def _note_origin(self, frame: CSIFrame) -> None:
        if self._origin is None:
            self._origin = frame.origin
        elif frame.origin is not self._origin:
            # A source must never switch between measured and synthetic mid-stream.
            raise SourceError(503, "MIXED_CSI_ORIGIN", "CSI origin changed within one source.")
