import asyncio

import pytest
from rlgl_core.contracts.enums import GamePhase
from rlgl_core.contracts.hardware import (
    DeviceCommand,
    DeviceDisplay,
    DeviceStatus,
    LightState,
    SoundCue,
)

from adapters.virtual import VirtualController


def display_command(
    sequence: int,
    light: LightState = LightState.GREEN,
    cue: SoundCue = SoundCue.NONE,
    command_id: str | None = None,
) -> DeviceCommand:
    return DeviceCommand(
        command_id=command_id or f"cmd-{sequence}",
        sequence=sequence,
        type="display.set",
        data=DeviceDisplay(light=light, phase=GamePhase.GREEN, sound_cue=cue),
    )


@pytest.mark.asyncio
async def test_commands_require_a_connection():
    device = VirtualController()
    with pytest.raises(ConnectionError):
        await device.apply(display_command(1))
    await device.connect()
    ack = await device.apply(display_command(1))
    assert (ack.status, ack.command_id, ack.sequence) == ("applied", "cmd-1", 1)
    await device.disconnect()


@pytest.mark.asyncio
async def test_display_set_and_reset():
    device = VirtualController()
    await device.connect()
    await device.apply(display_command(1, LightState.RED, SoundCue.RED))
    assert device.display.light == LightState.RED
    assert device.sound_log == [SoundCue.RED]
    reset = DeviceCommand(command_id="cmd-2", sequence=2, type="device.reset")
    assert (await device.apply(reset)).status == "applied"
    assert device.display is None
    await device.disconnect()


@pytest.mark.asyncio
async def test_duplicate_command_is_acknowledged_without_replaying_the_sound():
    device = VirtualController()
    await device.connect()
    command = display_command(1, LightState.GREEN, SoundCue.GREEN)
    first = await device.apply(command)
    second = await device.apply(command)  # a retry of the same command
    assert first == second
    assert device.sound_log == [SoundCue.GREEN]
    await device.disconnect()


@pytest.mark.asyncio
async def test_stale_sequence_is_rejected_and_does_not_change_the_display():
    device = VirtualController()
    await device.connect()
    await device.apply(display_command(5, LightState.GREEN))
    stale = await device.apply(display_command(4, LightState.RED, command_id="other"))
    assert (stale.status, stale.error_code) == ("rejected", "STALE_SEQUENCE")
    assert device.display.light == LightState.GREEN
    await device.disconnect()


@pytest.mark.asyncio
async def test_link_loss_falls_back_to_the_safe_indication_and_notifies():
    changes: list[DeviceStatus] = []
    device = VirtualController(on_change=changes.append)
    await device.connect()
    await device.apply(display_command(1, LightState.GREEN, SoundCue.GREEN))
    device.set_link(False)
    assert not device.connected
    assert device.display.light == LightState.OFF  # never a stale green
    assert device.display.sound_cue == SoundCue.NONE
    assert changes[-1].connected is False and changes[-1].error_code == "LINK_DOWN"
    with pytest.raises(ConnectionError):
        await device.apply(display_command(2))
    with pytest.raises(ConnectionError):
        await device.connect()
    device.set_link(True)
    await device.connect()
    assert device.connected and device.error_code is None
    await device.disconnect()


@pytest.mark.asyncio
async def test_commands_expire_into_the_safe_indication():
    changes: list[DeviceStatus] = []
    device = VirtualController(ttl_s=0.1, on_change=changes.append)
    await device.connect()
    await device.apply(display_command(1, LightState.GREEN))
    await asyncio.sleep(0.4)
    assert device.display.light == LightState.OFF
    assert device.error_code == "COMMAND_EXPIRED"
    assert device.connected  # the link is fine, the commands stopped
    count = len(changes)
    await asyncio.sleep(0.3)
    assert len(changes) == count  # reported once, not repeatedly
    await device.disconnect()


@pytest.mark.asyncio
async def test_an_unlit_device_does_not_expire():
    device = VirtualController(ttl_s=0.1)
    await device.connect()
    await device.apply(display_command(1, LightState.OFF))
    await asyncio.sleep(0.3)
    assert device.error_code is None
    await device.disconnect()
