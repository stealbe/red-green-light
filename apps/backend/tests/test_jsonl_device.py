"""JSON-lines transport against an in-process fake firmware (same protocol as the real one)."""

import asyncio
import json

import pytest
import pytest_asyncio
from rlgl_core.contracts.enums import GameMode, GamePhase, RoundEndReason
from rlgl_core.contracts.hardware import (
    DeviceCommand,
    DeviceDisplay,
    DeviceStatus,
    LightState,
    SoundCue,
)

from adapters.jsonl_stream import JsonLinesController, tcp_connection
from services.device_supervisor import DeviceSupervisor

GREEN_1 = 1000


class FakeFirmware:
    """Parses command lines, deduplicates by commandId, enforces monotonic sequence, acks."""

    def __init__(self) -> None:
        self.display: dict | None = None
        self.sound_log: list[str] = []
        self.received: list[dict] = []
        self.chatter = True
        self.silent = False
        self._acks: dict[str, dict] = {}
        self._last_sequence = -1
        self._server: asyncio.AbstractServer | None = None
        self._writers: list[asyncio.StreamWriter] = []

    @property
    def port(self) -> int:
        return self._server.sockets[0].getsockname()[1]

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._client, "127.0.0.1", 0)

    async def stop(self) -> None:
        for writer in self._writers:
            writer.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    def drop_clients(self) -> None:
        for writer in self._writers:
            writer.close()

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.append(writer)
        if self.chatter:
            writer.write(b'{"log":"firmware booted"}\n')
        while line := await reader.readline():
            command = json.loads(line)
            self.received.append(command)
            if self.silent:
                continue
            ack = self._handle(command)
            writer.write(json.dumps(ack).encode() + b"\n")
            await writer.drain()

    def _handle(self, command: dict) -> dict:
        cached = self._acks.get(command["commandId"])
        if cached is not None:
            return cached
        status, error = "applied", None
        if command["sequence"] <= self._last_sequence:
            status, error = "rejected", "STALE_SEQUENCE"
        else:
            self._last_sequence = command["sequence"]
            if command["type"] == "device.reset":
                self.display = None
            else:
                self.display = command["data"]
                if self.display.get("soundCue", "none") != "none":
                    self.sound_log.append(self.display["soundCue"])
        ack = {
            "schemaVersion": 1,
            "commandId": command["commandId"],
            "sequence": command["sequence"],
            "status": status,
            "errorCode": error,
        }
        self._acks[command["commandId"]] = ack
        return ack


async def wait_for(predicate, timeout_s: float = 3.0) -> None:
    async with asyncio.timeout(timeout_s):
        while not predicate():
            await asyncio.sleep(0.005)


def command(sequence: int, cue: SoundCue = SoundCue.NONE, cid: str | None = None) -> DeviceCommand:
    return DeviceCommand(
        command_id=cid or f"cmd-{sequence}",
        sequence=sequence,
        type="display.set",
        data=DeviceDisplay(light=LightState.GREEN, phase=GamePhase.GREEN, sound_cue=cue),
    )


@pytest_asyncio.fixture
async def firmware():
    device = FakeFirmware()
    await device.start()
    yield device
    await device.stop()


@pytest.mark.asyncio
async def test_commands_roundtrip_and_chatter_is_ignored(firmware):
    controller = JsonLinesController(tcp_connection("127.0.0.1", firmware.port))
    await controller.connect()
    ack = await controller.apply(command(1, SoundCue.GREEN))
    assert (ack.status, ack.command_id, ack.sequence) == ("applied", "cmd-1", 1)
    assert firmware.display["light"] == "green"
    assert firmware.received[0]["type"] == "display.set"
    assert firmware.received[0]["schemaVersion"] == 1  # wire format is camelCase JSON
    await controller.disconnect()


@pytest.mark.asyncio
async def test_duplicate_and_stale_commands_over_the_wire(firmware):
    controller = JsonLinesController(tcp_connection("127.0.0.1", firmware.port))
    await controller.connect()
    await controller.apply(command(5, SoundCue.GREEN))
    again = await controller.apply(command(5, SoundCue.GREEN))  # same id: a retry
    assert again.status == "applied" and firmware.sound_log == ["green"]
    stale = await controller.apply(command(4, cid="other"))
    assert (stale.status, stale.error_code) == ("rejected", "STALE_SEQUENCE")
    await controller.disconnect()


@pytest.mark.asyncio
async def test_apply_requires_a_connection_and_connect_failure_is_an_error():
    controller = JsonLinesController(tcp_connection("127.0.0.1", 1))
    with pytest.raises(ConnectionError):
        await controller.apply(command(1))
    with pytest.raises(OSError):
        await controller.connect()


@pytest.mark.asyncio
async def test_a_silent_device_times_out_the_caller_not_the_controller(firmware):
    firmware.silent = True
    controller = JsonLinesController(tcp_connection("127.0.0.1", firmware.port))
    await controller.connect()
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(controller.apply(command(1)), 0.1)
    assert controller.connected  # the link is still up; the supervisor decides what to do
    await controller.disconnect()


@pytest.mark.asyncio
async def test_connection_loss_fails_pending_commands_and_notifies(firmware):
    changes: list[DeviceStatus] = []
    controller = JsonLinesController(
        tcp_connection("127.0.0.1", firmware.port), on_change=changes.append
    )
    await controller.connect()
    await controller.apply(command(1))
    firmware.silent = True
    pending = asyncio.create_task(controller.apply(command(2)))
    await asyncio.sleep(0.05)
    firmware.drop_clients()
    with pytest.raises(ConnectionError):
        await pending
    await wait_for(lambda: bool(changes))
    assert changes[-1].connected is False and changes[-1].error_code == "LINK_DOWN"
    assert not controller.connected
    await controller.disconnect()


@pytest.mark.asyncio
async def test_supervisor_drives_the_firmware_over_tcp_and_reconnects(
    firmware, make_coordinator, clock
):
    coordinator = make_coordinator()
    await coordinator.startup()
    holder: dict = {}
    controller = JsonLinesController(
        tcp_connection("127.0.0.1", firmware.port), on_change=lambda s: holder["s"].report(s)
    )
    supervisor = DeviceSupervisor(
        coordinator,
        controller,
        ack_timeout_s=0.3,
        housekeeping_s=0.01,
        keepalive_s=60,
        reconnect_min_s=0.02,
        reconnect_max_s=0.05,
    )
    holder["s"] = supervisor
    await supervisor.start()
    try:
        await wait_for(lambda: supervisor.status.connected)
        await coordinator.set_config(
            coordinator.config().model_copy(update={"game_mode": GameMode.A, "player_count": 2})
        )
        await coordinator.start_game()
        clock.advance(GREEN_1 + 100)
        await coordinator.tick()
        await wait_for(lambda: firmware.display and firmware.display["phase"] == "green")
        assert firmware.display["light"] == "green"
        assert firmware.sound_log == ["green"]

        firmware.drop_clients()  # the link breaks; the game keeps running
        await wait_for(lambda: not supervisor.status.connected)
        assert coordinator.snapshot().phase == GamePhase.GREEN
        await wait_for(lambda: supervisor.status.connected and len(firmware._writers) > 1)
        assert firmware.sound_log == ["green"]  # no replay after reconnecting

        await coordinator.stop_game()
        await wait_for(lambda: firmware.display and firmware.display["phase"] == "finished")
        assert coordinator.snapshot().result.reason == RoundEndReason.STOPPED
    finally:
        await supervisor.stop()
        await coordinator.shutdown()
