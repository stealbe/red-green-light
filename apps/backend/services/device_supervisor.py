"""Hardware controller supervisor (hardware.md).

A pure *consumer* of the event bus: it turns published game state into a desired device display,
sends it through any ``HardwareController`` and reports the controller's health as
``device.updated``. It never calls the coordinator's mutating methods and a controller failure
cannot change scoring. The same code drives the virtual, TCP/JSON-lines and future physical
controllers because they all speak the same command/ack schema.
"""

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

from rlgl_core.contracts.api import GameSnapshot
from rlgl_core.contracts.enums import GameMode, GamePhase, RoundEndReason
from rlgl_core.contracts.hardware import (
    DeviceCommand,
    DeviceDisplay,
    DeviceStatus,
    LightState,
    SoundCue,
)
from rlgl_core.contracts.ports import HardwareController

from services.event_bus import EventBus, Subscriber

log = logging.getLogger("rlgl.device")

# Marks "no event arrived before the housekeeping deadline" (None is already the overflow signal).
_IDLE: Any = object()

_FINISH_MESSAGE = {
    RoundEndReason.WINNER: "WINNER",
    RoundEndReason.VIOLATION: "VIOLATION",
    RoundEndReason.ALL_ELIMINATED: "ALL OUT",
    RoundEndReason.TIMEOUT: "TIME UP",
    RoundEndReason.STOPPED: "STOPPED",
    RoundEndReason.SOURCE_UNAVAILABLE: "NO SIGNAL",
}


class EventSource(Protocol):
    bus: EventBus

    def open_subscription(self) -> tuple[Subscriber, dict[str, Any]]: ...


def build_display(
    snapshot: GameSnapshot, *, elapsed_ms: int = 0, cue: SoundCue = SoundCue.NONE
) -> DeviceDisplay:
    """The desired device state for a game snapshot (pure; ``elapsed_ms`` since it was taken)."""
    remaining: int | None = None
    if snapshot.phase_ends_at_session_ms is not None and snapshot.session_time_ms is not None:
        remaining = max(
            0, snapshot.phase_ends_at_session_ms - (snapshot.session_time_ms + elapsed_ms)
        )
    phase = snapshot.phase
    light = {
        GamePhase.GREEN: LightState.GREEN,
        GamePhase.RED_GRACE: LightState.RED,  # red indication, no penalty until actual RED
        GamePhase.RED: LightState.RED,
    }.get(phase, LightState.OFF)
    message: str | None = None
    winner_id: str | None = None
    if phase == GamePhase.FINISHED and snapshot.result is not None:
        reason = snapshot.result.reason
        message = _FINISH_MESSAGE[reason]
        winner_id = snapshot.result.winner_id
        if reason == RoundEndReason.WINNER:
            light = LightState.GREEN
            message = f"WINNER {winner_id}" if winner_id else "FINISH"
        elif reason == RoundEndReason.VIOLATION:
            light = LightState.RED
    return DeviceDisplay(
        light=light,
        phase=phase,
        remaining_ms=remaining,
        sound_cue=cue,
        message=message,
        winner_id=winner_id,
    )


def cue_for_entering(snapshot: GameSnapshot) -> SoundCue:
    """One-shot sound for a phase that was just entered."""
    if snapshot.phase == GamePhase.GREEN:
        return SoundCue.GREEN
    if snapshot.phase == GamePhase.RED_GRACE:
        return SoundCue.RED
    if snapshot.phase == GamePhase.FINISHED and snapshot.result is not None:
        if snapshot.result.reason == RoundEndReason.WINNER:
            return SoundCue.FINISH
        if snapshot.result.reason == RoundEndReason.VIOLATION:
            return SoundCue.VIOLATION
    return SoundCue.NONE


def _stable_key(status: DeviceStatus) -> tuple[Any, ...]:
    """Status identity ignoring the ticking timer, so keep-alives do not spam the stream."""
    display = status.display.model_copy(update={"remaining_ms": None}) if status.display else None
    return (status.connected, display, status.error_code)


class DeviceSupervisor:
    def __init__(
        self,
        source: EventSource,
        controller: HardwareController,
        *,
        ack_timeout_s: float = 1.0,
        retries: int = 2,
        keepalive_s: float = 5.0,
        housekeeping_s: float = 0.5,
        reconnect_min_s: float = 0.5,
        reconnect_max_s: float = 10.0,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self.controller = controller
        self._source = source
        self._ack_timeout_s = ack_timeout_s
        self._retries = retries
        self._keepalive_s = keepalive_s
        self._housekeeping_s = housekeeping_s
        self._reconnect_min_s = reconnect_min_s
        self._reconnect_max_s = reconnect_max_s
        self._now = now

        self._status = DeviceStatus(connected=False)
        self._published_key: tuple[Any, ...] | None = None
        self._connected = False
        self._next_connect_at = 0.0
        self._backoff_s = reconnect_min_s
        self._sequence = 0
        self._last_sent_at = 0.0
        self._snapshot: GameSnapshot | None = None
        self._snapshot_at = 0.0
        self._phase_key: tuple[str | None, GamePhase] | None = None
        self._device_has_display = False
        self._task: asyncio.Task[None] | None = None

    @property
    def status(self) -> DeviceStatus:
        return self._status

    # -------------------------------------------------------------------- lifecycle

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="rlgl-device-supervisor")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        with contextlib.suppress(Exception):
            await self.controller.disconnect()

    def request_reconnect(self) -> None:
        """Retry the connection at the next housekeeping tick, skipping any grown backoff.

        For an explicit "restore" by the host: after a long outage the automatic retry delay can
        be as long as ``reconnect_max_s``, which would make the button look broken.
        """
        self._backoff_s = self._reconnect_min_s
        self._next_connect_at = 0.0

    def report(self, status: DeviceStatus) -> None:
        """Device-initiated change (link loss, command expiry); wired to the controller."""
        self._status = status
        if not status.connected:
            self._connected = False
            self._next_connect_at = self._now() + self._backoff_s
        self._publish()

    # ------------------------------------------------------------------------ loop

    async def _run(self) -> None:
        while True:
            subscriber, first = self._source.open_subscription()
            try:
                self._take_snapshot(first["data"]["game"])
                await self._try_connect()
                # Housekeeping (reconnect, keep-alive) is driven by the clock, NOT by the queue
                # going idle: during a live round events arrive continuously, so an idle-only
                # trigger would never fire and the device would never reconnect.
                next_housekeeping = self._now() + self._housekeeping_s
                while True:
                    wait_s = max(0.0, next_housekeeping - self._now())
                    try:
                        message = await asyncio.wait_for(subscriber.queue.get(), wait_s)
                    except TimeoutError:
                        message = _IDLE
                    if message is None:
                        break  # queue overflowed: re-open and resync from a fresh snapshot
                    if message is not _IDLE:
                        await self._handle(message)
                    if self._now() >= next_housekeeping:
                        await self._housekeeping()
                        next_housekeeping = self._now() + self._housekeeping_s
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Device supervisor failed; resynchronizing")
                await asyncio.sleep(self._housekeeping_s)
            finally:
                self._source.bus.unsubscribe(subscriber)

    async def _handle(self, message: dict[str, Any]) -> None:
        kind = message["type"]
        if kind == "game.state":
            self._take_snapshot(message["data"])
            await self._deliver(cue=self._transition_cue())
        elif kind == "game.violation" and self._snapshot is not None:
            # A: a player is eliminated while the round goes on, so the display stays the same.
            await self._deliver(cue=SoundCue.VIOLATION)

    def _take_snapshot(self, data: dict[str, Any]) -> None:
        self._snapshot = GameSnapshot.model_validate(data)
        self._snapshot_at = self._now()

    def _transition_cue(self) -> SoundCue:
        snapshot = self._snapshot
        if snapshot is None:
            return SoundCue.NONE
        key = (snapshot.session_id, snapshot.phase)
        if key == self._phase_key:
            return SoundCue.NONE
        self._phase_key = key
        return cue_for_entering(snapshot)

    async def _housekeeping(self) -> None:
        if not self._connected:
            if self._now() >= self._next_connect_at:
                await self._try_connect()
        elif self._now() - self._last_sent_at >= self._keepalive_s:
            await self._deliver(cue=SoundCue.NONE)  # keep-alive: refresh the device TTL

    # --------------------------------------------------------------------- delivery

    def _desired(self, cue: SoundCue) -> DeviceDisplay | None:
        """B does not use the controller (hardware.md); A drives it from the snapshot."""
        snapshot = self._snapshot
        if snapshot is None or snapshot.game_mode == GameMode.B:
            return None
        elapsed = int((self._now() - self._snapshot_at) * 1000)
        return build_display(snapshot, elapsed_ms=elapsed, cue=cue)

    async def _deliver(self, *, cue: SoundCue) -> None:
        if not self._connected:
            return  # the latest state is re-sent (without sound) after reconnecting
        display = self._desired(cue)
        if display is None:
            if not self._device_has_display:
                return
            command = self._command("device.reset", None)
        else:
            command = self._command("display.set", display)
        if await self._send(command):
            self._device_has_display = display is not None

    def _command(self, kind: str, display: DeviceDisplay | None) -> DeviceCommand:
        self._sequence += 1
        snapshot = self._snapshot
        return DeviceCommand(
            command_id=f"cmd-{self._sequence:06d}",
            session_id=snapshot.session_id if snapshot else None,
            sequence=self._sequence,
            type=kind,  # type: ignore[arg-type]
            data=display,
        )

    async def _send(self, command: DeviceCommand) -> bool:
        """Bounded retries with the same command ID, so the device can deduplicate."""
        for _attempt in range(self._retries + 1):
            try:
                ack = await asyncio.wait_for(self.controller.apply(command), self._ack_timeout_s)
            except (TimeoutError, ConnectionError, OSError):
                continue
            self._last_sent_at = self._now()
            if ack.status == "applied":
                self._status = DeviceStatus(connected=True, display=command.data, error_code=None)
                self._publish()
                return True
            self._status = self._status.model_copy(update={"error_code": ack.error_code})
            self._publish()
            return False
        self._mark_unreachable()
        return False

    async def _try_connect(self) -> None:
        try:
            await asyncio.wait_for(self.controller.connect(), self._ack_timeout_s)
        except (TimeoutError, ConnectionError, OSError):
            self._connected = False
            self._next_connect_at = self._now() + self._backoff_s
            self._backoff_s = min(self._backoff_s * 2, self._reconnect_max_s)
            self._status = DeviceStatus(connected=False, error_code="DEVICE_UNREACHABLE")
            self._publish()
            return
        self._connected = True
        self._backoff_s = self._reconnect_min_s
        self._device_has_display = False
        self._status = DeviceStatus(connected=True)
        self._publish()
        await self._deliver(cue=SoundCue.NONE)  # latest state, never a replayed sound

    def _mark_unreachable(self) -> None:
        self._connected = False
        self._next_connect_at = self._now() + self._backoff_s
        self._status = DeviceStatus(connected=False, error_code="DEVICE_UNREACHABLE")
        self._publish()

    def _publish(self) -> None:
        status = self._status
        momentary = status.display is not None and status.display.sound_cue != SoundCue.NONE
        key = _stable_key(status)
        if key == self._published_key and not momentary:
            return
        self._published_key = key
        self._source.bus.publish("device.updated", status)
