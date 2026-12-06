"""CSI over a serial port (the receiver's USB port). Needs ``pyserial``."""

import asyncio
import contextlib
import logging
import threading
from collections.abc import Callable
from typing import Any

import serial
from rlgl_core.csi.wire import WireError, WireStreamDecoder, to_csi_frame

from providers.base import SourceError, unix_ms
from providers.csi.frames import QueuedFrameProvider

log = logging.getLogger("rlgl.csi.serial")

DEFAULT_BAUD = 921_600
READ_TIMEOUT_S = 0.1


class SerialCsiProvider(QueuedFrameProvider):
    kind = "serial"

    def __init__(
        self,
        port: str,
        *,
        baudrate: int = DEFAULT_BAUD,
        source_id: str = "csi-serial-1",
        host_clock_ms: Callable[[], int] = unix_ms,
        opener: Callable[..., Any] = serial.Serial,
    ) -> None:
        super().__init__(source_id=source_id, host_clock_ms=host_clock_ms)
        self._port = port
        self._baud = baudrate
        self._opener = opener
        self._decoder = WireStreamDecoder()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._error: str | None = None

    def describe(self) -> str:
        return f"CSI serial {self._port} @ {self._baud} ({self.origin.value})"

    async def _start(self) -> None:
        if not self._port:
            raise SourceError(409, "CSI_NOT_CONFIGURED", "CSI_SERIAL_PORT is not set.")
        try:
            handle = self._opener(self._port, self._baud, timeout=READ_TIMEOUT_S)
        except (serial.SerialException, OSError, ValueError) as exc:
            raise SourceError(
                503, "CSI_SERIAL_UNAVAILABLE", f"Cannot open {self._port}: {exc}"
            ) from exc
        self._loop = asyncio.get_running_loop()
        self._stop_event.clear()
        self._decoder = WireStreamDecoder()
        self._thread = threading.Thread(
            target=self._read_loop, args=(handle,), name="csi-serial", daemon=True
        )
        self._thread.start()

    async def _stop(self) -> None:
        self._stop_event.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            await asyncio.to_thread(thread.join, 2.0)

    def _read_loop(self, handle: Any) -> None:
        try:
            while not self._stop_event.is_set():
                data = handle.read(max(1, getattr(handle, "in_waiting", 0) or 1))
                if data and self._loop is not None:
                    self._loop.call_soon_threadsafe(self._on_bytes, bytes(data))
        except (serial.SerialException, OSError) as exc:
            self._error = str(exc)
            log.warning("serial read failed: %s", exc)
        finally:
            with contextlib.suppress(serial.SerialException, OSError):
                handle.close()

    def _on_bytes(self, data: bytes) -> None:
        before = self._decoder.crc_errors
        for wire in self._decoder.feed(data):
            try:
                frame = to_csi_frame(
                    wire, source_id=self.source_id, host_timestamp_ms=self.host_now_ms()
                )
            except WireError as exc:
                self.stats.bad += 1
                log.debug("frame rejected: %s", exc)
                continue
            self._accept(frame)
        self.stats.bad += self._decoder.crc_errors - before

    @property
    def error(self) -> str | None:
        return self._error
