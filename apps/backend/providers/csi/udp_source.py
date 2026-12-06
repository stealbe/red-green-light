"""CSI over UDP: one RLCSI datagram = one frame (the receiver sends them over Wi-Fi)."""

import asyncio
import logging
from collections.abc import Callable

from rlgl_core.csi.wire import WireError, decode_wire, to_csi_frame

from providers.base import SourceError, unix_ms
from providers.csi.frames import QueuedFrameProvider

log = logging.getLogger("rlgl.csi.udp")


class _Protocol(asyncio.DatagramProtocol):
    def __init__(self, owner: "UdpCsiProvider") -> None:
        self._owner = owner

    def datagram_received(self, data: bytes, addr: tuple[str | int, ...]) -> None:
        self._owner._on_datagram(data)


class UdpCsiProvider(QueuedFrameProvider):
    kind = "udp"

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5005,
        *,
        source_id: str = "csi-udp-1",
        host_clock_ms: Callable[[], int] = unix_ms,
    ) -> None:
        super().__init__(source_id=source_id, host_clock_ms=host_clock_ms)
        self._host = host
        self._port = port
        self._transport: asyncio.DatagramTransport | None = None

    def describe(self) -> str:
        return f"CSI udp {self._host}:{self.port} ({self.origin.value})"

    @property
    def port(self) -> int:
        """The bound port (useful when ``port=0`` asked the OS to choose)."""
        if self._transport is not None:
            return int(self._transport.get_extra_info("sockname")[1])
        return self._port

    async def _start(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            transport, _ = await loop.create_datagram_endpoint(
                lambda: _Protocol(self), local_addr=(self._host, self._port)
            )
        except OSError as exc:
            raise SourceError(
                503, "CSI_UDP_UNAVAILABLE", f"Cannot listen on {self._host}:{self._port}: {exc}"
            ) from exc
        self._transport = transport  # type: ignore[assignment]

    async def _stop(self) -> None:
        transport, self._transport = self._transport, None
        if transport is not None:
            transport.close()

    def _on_datagram(self, data: bytes) -> None:
        try:
            frame = to_csi_frame(
                decode_wire(data), source_id=self.source_id, host_timestamp_ms=self.host_now_ms()
            )
        except WireError as exc:
            self.stats.bad += 1
            log.debug("datagram rejected: %s", exc)
            return
        self._accept(frame)
