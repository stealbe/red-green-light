"""HardwareController over a JSON-lines byte stream (serial bridge, TCP, Wokwi RFC2217 gateway).

One ``DeviceCommand`` per line out, one ``DeviceAck`` per line back. The transport is injected as
an ``open_connection`` coroutine, so the command schema stays independent of how bytes travel
(hardware.md). Retried commands keep their ID, so the device can deduplicate them.
"""

import asyncio
import contextlib
import json
import logging
from collections.abc import Awaitable, Callable

from pydantic import ValidationError
from rlgl_core.contracts.hardware import DeviceAck, DeviceCommand, DeviceStatus

log = logging.getLogger("rlgl.device.jsonl")

OpenConnection = Callable[[], Awaitable[tuple[asyncio.StreamReader, asyncio.StreamWriter]]]


def tcp_connection(host: str, port: int) -> OpenConnection:
    return lambda: asyncio.open_connection(host, port)


class JsonLinesController:
    def __init__(
        self,
        open_connection: OpenConnection,
        *,
        on_change: Callable[[DeviceStatus], None] | None = None,
    ) -> None:
        self._open = open_connection
        self.on_change = on_change
        self.connected = False
        self._writer: asyncio.StreamWriter | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._pending: dict[str, asyncio.Future[DeviceAck]] = {}

    async def connect(self) -> None:
        await self.disconnect()
        reader, writer = await self._open()
        self._writer = writer
        self.connected = True
        self._reader_task = asyncio.create_task(self._read(reader), name="jsonl-device-reader")

    async def disconnect(self) -> None:
        task, self._reader_task = self._reader_task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        writer, self._writer = self._writer, None
        if writer is not None:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()
        self.connected = False
        self._fail_pending(ConnectionError("Disconnected"))

    async def apply(self, command: DeviceCommand) -> DeviceAck:
        writer = self._writer
        if not self.connected or writer is None:
            raise ConnectionError("The device is not connected")
        future = self._pending.get(command.command_id)
        if future is None or future.done():
            future = asyncio.get_running_loop().create_future()
            self._pending[command.command_id] = future
        try:
            writer.write(command.model_dump_json(by_alias=True).encode() + b"\n")
            await writer.drain()
        except OSError as exc:
            self._pending.pop(command.command_id, None)
            raise ConnectionError(str(exc)) from exc
        try:
            return await asyncio.shield(future)
        finally:
            if future.done():
                self._pending.pop(command.command_id, None)

    # ------------------------------------------------------------------- internals

    async def _read(self, reader: asyncio.StreamReader) -> None:
        try:
            while line := await reader.readline():
                self._handle_line(line)
        except (OSError, asyncio.IncompleteReadError, ValueError):
            pass
        self.connected = False
        self._fail_pending(ConnectionError("The device closed the connection"))
        if self.on_change is not None:
            self.on_change(DeviceStatus(connected=False, error_code="LINK_DOWN"))

    def _handle_line(self, line: bytes) -> None:
        try:
            payload = json.loads(line)
            if not isinstance(payload, dict) or "status" not in payload:
                return  # device logs / status chatter are not acknowledgements
            ack = DeviceAck.model_validate(payload)
        except (ValueError, ValidationError):
            log.warning("Ignoring an unparsable device line: %r", line[:120])
            return
        future = self._pending.get(ack.command_id)
        if future is not None and not future.done():
            future.set_result(ack)

    def _fail_pending(self, error: Exception) -> None:
        pending, self._pending = self._pending, {}
        for future in pending.values():
            if not future.done():
                future.set_exception(error)
