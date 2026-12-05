"""In-memory virtual traffic-light controller (hardware.md: implemented first, shown in the web UI).

It behaves like the firmware: it applies ``display.set`` / ``device.reset`` commands, acknowledges
them, ignores duplicate command IDs (no sound replay on retry), rejects stale sequences and falls
back to a safe indication (everything off, no audio) when commands stop arriving or the link drops.
It never touches game state.
"""

import asyncio
import contextlib
import time
from collections import OrderedDict
from collections.abc import Callable

from rlgl_core.contracts.enums import GamePhase
from rlgl_core.contracts.hardware import (
    DeviceAck,
    DeviceCommand,
    DeviceDisplay,
    DeviceStatus,
    LightState,
    SoundCue,
)

ACK_CACHE_SIZE = 64
SOUND_LOG_SIZE = 50


def safe_display(phase: GamePhase = GamePhase.IDLE, message: str | None = None) -> DeviceDisplay:
    """Agreed safe indication: everything off, no audio. Never leaves a stale green behind."""
    return DeviceDisplay(
        light=LightState.OFF, phase=phase, sound_cue=SoundCue.NONE, message=message
    )


class VirtualController:
    def __init__(
        self,
        *,
        ttl_s: float = 15.0,
        now: Callable[[], float] = time.monotonic,
        on_change: Callable[[DeviceStatus], None] | None = None,
    ) -> None:
        self._ttl_s = ttl_s
        self._now = now
        self.on_change = on_change
        self.link_up = True  # simulated physical link, toggled by set_link()
        self.connected = False
        self.display: DeviceDisplay | None = None
        self.error_code: str | None = None
        self.sound_log: list[SoundCue] = []
        self._acks: OrderedDict[str, DeviceAck] = OrderedDict()
        self._last_sequence = -1
        self._last_command_at = 0.0
        self._watchdog: asyncio.Task[None] | None = None

    def status(self) -> DeviceStatus:
        return DeviceStatus(
            connected=self.connected, display=self.display, error_code=self.error_code
        )

    # ------------------------------------------------------------ HardwareController

    async def connect(self) -> None:
        if not self.link_up:
            raise ConnectionError("The virtual link is down")
        self.connected = True
        self.error_code = None
        self._last_command_at = self._now()
        if self._watchdog is None:
            self._watchdog = asyncio.create_task(self._watch(), name="virtual-device-watchdog")
        self._notify()

    async def disconnect(self) -> None:
        self.connected = False
        self.display = None
        if self._watchdog is not None:
            self._watchdog.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watchdog
            self._watchdog = None

    async def apply(self, command: DeviceCommand) -> DeviceAck:
        if not self.connected or not self.link_up:
            raise ConnectionError("The virtual device is not connected")
        cached = self._acks.get(command.command_id)
        if cached is not None:
            return cached  # retry of an applied/rejected command: idempotent, no re-execution
        if command.sequence <= self._last_sequence:
            return self._remember(command, "rejected", "STALE_SEQUENCE")

        self._last_sequence = command.sequence
        self._last_command_at = self._now()
        if command.type == "device.reset":
            self.display = None
            self.error_code = None
        elif command.data is not None:
            self.display = command.data
            self.error_code = None
            if command.data.sound_cue != SoundCue.NONE:
                self.sound_log = [*self.sound_log, command.data.sound_cue][-SOUND_LOG_SIZE:]
        ack = self._remember(command, "applied", None)
        self._notify()
        return ack

    # ------------------------------------------------------------------ simulation

    def set_link(self, up: bool) -> None:
        """Simulate losing/restoring the physical link (engineering aid)."""
        self.link_up = up
        if not up and self.connected:
            self.connected = False
            self._enter_safe_state("LINK_DOWN")

    # ------------------------------------------------------------------- internals

    def _remember(self, command: DeviceCommand, status: str, error: str | None) -> DeviceAck:
        ack = DeviceAck(
            command_id=command.command_id,
            sequence=command.sequence,
            status=status,  # type: ignore[arg-type]
            error_code=error,
        )
        self._acks[command.command_id] = ack
        while len(self._acks) > ACK_CACHE_SIZE:
            self._acks.popitem(last=False)
        return ack

    def _enter_safe_state(self, error_code: str) -> None:
        phase = self.display.phase if self.display else GamePhase.IDLE
        self.display = safe_display(phase, "SIGNAL LOST")
        self.error_code = error_code
        self._notify()

    def _notify(self) -> None:
        if self.on_change is not None:
            self.on_change(self.status())

    async def _watch(self) -> None:
        """Command expiry: no command for ``ttl`` seconds -> safe indication."""
        while True:
            await asyncio.sleep(max(self._ttl_s / 4, 0.01))
            lit = self.display is not None and self.display.light != LightState.OFF
            if self.connected and lit and self._now() - self._last_command_at > self._ttl_s:
                self._enter_safe_state("COMMAND_EXPIRED")
