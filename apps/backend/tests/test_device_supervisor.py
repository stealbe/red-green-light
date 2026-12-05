import asyncio

import pytest
import pytest_asyncio
from rlgl_core.contracts.api import GameSnapshot
from rlgl_core.contracts.enums import (
    GameMode,
    GamePhase,
    MotionState,
    RoundEndReason,
)
from rlgl_core.contracts.events import SystemErrorData
from rlgl_core.contracts.game import RoundResult
from rlgl_core.contracts.hardware import DeviceAck, LightState, SoundCue

from adapters.virtual import VirtualController
from services.device_supervisor import DeviceSupervisor, build_display, cue_for_entering

GREEN_1 = 1000
GRACE_1 = 3000
RED_1 = 3500


async def wait_for(predicate, timeout_s: float = 3.0) -> None:
    async with asyncio.timeout(timeout_s):
        while not predicate():
            await asyncio.sleep(0.005)


async def advance_to(coordinator, clock, session_ms: int) -> None:
    clock.advance(session_ms - coordinator.engine.session_time_ms())
    await coordinator.tick()


def snapshot(**overrides) -> GameSnapshot:
    values = {
        "session_id": "s-1",
        "phase": GamePhase.GREEN,
        "game_mode": GameMode.A,
        "session_time_ms": 1200,
        "phase_ends_at_session_ms": 3000,
        "last_event_sequence": 5,
    }
    values.update(overrides)
    if values["phase"] == GamePhase.IDLE:  # an idle snapshot carries no session
        values.update(session_id=None, session_time_ms=None, phase_ends_at_session_ms=None)
    return GameSnapshot(**values)


def finished(reason: RoundEndReason, winner: str | None = None) -> GameSnapshot:
    return snapshot(
        phase=GamePhase.FINISHED,
        phase_ends_at_session_ms=None,
        result=RoundResult(reason=reason, winner_id=winner, finished_at_session_ms=4000),
    )


# ---------------------------------------------------------------- pure translation


def test_green_shows_green_with_the_remaining_time():
    display = build_display(snapshot(), elapsed_ms=300, cue=SoundCue.GREEN)
    assert (display.light, display.remaining_ms, display.sound_cue) == (
        LightState.GREEN,
        1500,
        SoundCue.GREEN,
    )


@pytest.mark.parametrize(
    ("phase", "light"),
    [
        (GamePhase.IDLE, LightState.OFF),
        (GamePhase.COUNTDOWN, LightState.OFF),
        (GamePhase.RED_GRACE, LightState.RED),  # red indication, penalty only from RED
        (GamePhase.RED, LightState.RED),
    ],
)
def test_phase_to_light(phase, light):
    assert build_display(snapshot(phase=phase)).light == light


def test_remaining_never_goes_negative_and_is_absent_without_a_deadline():
    assert build_display(snapshot(), elapsed_ms=99_999).remaining_ms == 0
    assert build_display(snapshot(phase_ends_at_session_ms=None)).remaining_ms is None


def test_finished_displays_and_cues():
    win = finished(RoundEndReason.WINNER, "2")
    display = build_display(win)
    assert (display.light, display.message, display.winner_id) == (
        LightState.GREEN,
        "WINNER 2",
        "2",
    )
    assert cue_for_entering(win) == SoundCue.FINISH
    violation = finished(RoundEndReason.VIOLATION)
    assert build_display(violation).light == LightState.RED
    assert cue_for_entering(violation) == SoundCue.VIOLATION
    timeout = finished(RoundEndReason.TIMEOUT)
    assert (build_display(timeout).light, build_display(timeout).message) == (
        LightState.OFF,
        "TIME UP",
    )
    assert cue_for_entering(timeout) == SoundCue.NONE


def test_entering_cues():
    assert cue_for_entering(snapshot(phase=GamePhase.GREEN)) == SoundCue.GREEN
    assert cue_for_entering(snapshot(phase=GamePhase.RED_GRACE)) == SoundCue.RED
    assert cue_for_entering(snapshot(phase=GamePhase.RED)) == SoundCue.NONE
    assert cue_for_entering(snapshot(phase=GamePhase.COUNTDOWN)) == SoundCue.NONE


# --------------------------------------------------------------------- integration


@pytest_asyncio.fixture
async def rig(make_coordinator, clock):
    """Coordinator (manual clock) + virtual device + supervisor (real, fast housekeeping)."""
    coordinator = make_coordinator()
    await coordinator.startup()
    holder: dict = {}
    device = VirtualController(on_change=lambda status: holder["supervisor"].report(status))
    supervisor = DeviceSupervisor(
        coordinator,
        device,
        housekeeping_s=0.01,
        keepalive_s=60,
        reconnect_min_s=0.02,
        reconnect_max_s=0.05,
    )
    holder["supervisor"] = supervisor
    await supervisor.start()
    await wait_for(lambda: supervisor.status.connected)
    yield coordinator, device, supervisor, clock
    await supervisor.stop()
    await coordinator.shutdown()


async def settle(supervisor, device) -> None:
    """Let the supervisor drain the events produced so far."""
    await asyncio.sleep(0.05)


async def configure_a(coordinator) -> None:
    await coordinator.set_config(
        coordinator.config().model_copy(update={"game_mode": GameMode.A, "player_count": 2})
    )


@pytest.mark.asyncio
async def test_mode_a_round_drives_lights_and_sounds(rig, make_obs):
    coordinator, device, supervisor, clock = rig
    await configure_a(coordinator)
    await coordinator.start_game()
    await wait_for(lambda: device.display is not None)
    assert device.display.phase == GamePhase.COUNTDOWN and device.display.light == LightState.OFF

    await advance_to(coordinator, clock, GREEN_1 + 100)
    await wait_for(lambda: device.display.phase == GamePhase.GREEN)
    assert device.display.light == LightState.GREEN
    await advance_to(coordinator, clock, GRACE_1 + 100)
    await wait_for(lambda: device.display.phase == GamePhase.RED_GRACE)
    assert device.display.light == LightState.RED
    await advance_to(coordinator, clock, RED_1 + 100)
    await wait_for(lambda: device.display.phase == GamePhase.RED)

    await coordinator.ingest(make_obs(coordinator, MotionState.MOVE, track="track-1"))
    await wait_for(lambda: SoundCue.VIOLATION in device.sound_log)
    assert coordinator.snapshot().phase == GamePhase.RED  # A: the round goes on
    assert device.display.light == LightState.RED

    await advance_to(coordinator, clock, 4600)
    await wait_for(lambda: device.display.phase == GamePhase.GREEN)
    await coordinator.ingest(
        make_obs(coordinator, MotionState.STILL, track="track-2", zone="finish")
    )
    await wait_for(lambda: device.display.phase == GamePhase.FINISHED)
    assert device.display.light == LightState.GREEN
    assert device.display.message == "WINNER 2"
    assert device.sound_log == [
        SoundCue.GREEN,
        SoundCue.RED,
        SoundCue.VIOLATION,
        SoundCue.GREEN,
        SoundCue.FINISH,
    ]


@pytest.mark.asyncio
async def test_each_phase_sounds_once_even_if_state_is_republished(rig, make_obs):
    coordinator, device, supervisor, clock = rig
    await configure_a(coordinator)
    await coordinator.start_game()
    await advance_to(coordinator, clock, GREEN_1 + 100)
    await wait_for(lambda: SoundCue.GREEN in device.sound_log)
    for sequence, motion in enumerate([MotionState.MOVE, MotionState.STILL, MotionState.MOVE], 1):
        # each telemetry change republishes game.state in the same phase
        await coordinator.ingest(make_obs(coordinator, motion, track="track-1", sequence=sequence))
    await settle(supervisor, device)
    assert device.sound_log == [SoundCue.GREEN]


@pytest.mark.asyncio
async def test_mode_b_does_not_use_the_controller(rig):
    coordinator, device, supervisor, clock = rig
    await coordinator.start_game()
    await advance_to(coordinator, clock, GREEN_1 + 100)
    await settle(supervisor, device)
    assert device.display is None and device.sound_log == []
    assert supervisor.status.connected and supervisor.status.display is None


@pytest.mark.asyncio
async def test_switching_from_a_to_b_clears_the_device(rig):
    coordinator, device, supervisor, clock = rig
    await configure_a(coordinator)
    await coordinator.start_game()
    await wait_for(lambda: device.display is not None)
    await coordinator.reset_game()
    await coordinator.set_config(coordinator.config().model_copy(update={"game_mode": GameMode.B}))
    await wait_for(lambda: device.display is None)


@pytest.mark.asyncio
async def test_link_loss_then_restore_resyncs_the_latest_state_without_replaying_sound(rig):
    coordinator, device, supervisor, clock = rig
    await configure_a(coordinator)
    await coordinator.start_game()
    await advance_to(coordinator, clock, GREEN_1 + 100)
    await wait_for(lambda: device.display and device.display.phase == GamePhase.GREEN)

    device.set_link(False)
    await wait_for(lambda: not supervisor.status.connected)
    assert device.display.light == LightState.OFF  # safe indication while disconnected
    await advance_to(coordinator, clock, GRACE_1 + 100)  # the game continues regardless
    await settle(supervisor, device)
    assert coordinator.snapshot().phase == GamePhase.RED_GRACE

    device.set_link(True)
    await wait_for(
        lambda: supervisor.status.connected and device.display.phase == GamePhase.RED_GRACE
    )
    assert device.display.light == LightState.RED
    assert device.display.sound_cue == SoundCue.NONE
    assert device.sound_log == [SoundCue.GREEN]  # the missed RED cue is not replayed late


class FlakyController:
    """Wraps a controller; the first ``failures`` applies time out (the device never answers)."""

    def __init__(self, inner: VirtualController, failures: int) -> None:
        self.inner = inner
        self.failures = failures
        self.seen: list[str] = []

    async def connect(self):
        await self.inner.connect()

    async def disconnect(self):
        await self.inner.disconnect()

    async def apply(self, command) -> DeviceAck:
        self.seen.append(command.command_id)
        if self.failures > 0:
            self.failures -= 1
            await asyncio.sleep(10)  # no ack within the timeout
        return await self.inner.apply(command)


@pytest.mark.asyncio
async def test_timed_out_commands_are_retried_with_the_same_id(make_coordinator, clock):
    coordinator = make_coordinator()
    await coordinator.startup()
    inner = VirtualController()
    flaky = FlakyController(inner, failures=2)
    supervisor = DeviceSupervisor(
        coordinator, flaky, ack_timeout_s=0.05, retries=2, housekeeping_s=0.01, keepalive_s=60
    )
    await supervisor.start()
    try:
        await wait_for(lambda: supervisor.status.connected)
        await configure_a(coordinator)
        await coordinator.start_game()
        await wait_for(lambda: inner.display is not None)
        ids = flaky.seen[:3]
        assert len(set(ids)) == 1 and len(ids) == 3  # two timeouts + one success, same command
        assert supervisor.status.connected
    finally:
        await supervisor.stop()
        await coordinator.shutdown()


class DeadController:
    async def connect(self):
        raise ConnectionError("no device")

    async def disconnect(self):
        pass

    async def apply(self, command):
        raise ConnectionError("no device")


@pytest.mark.asyncio
async def test_an_unreachable_device_is_reported_and_never_affects_the_game(
    make_coordinator, clock, make_obs
):
    coordinator = make_coordinator()
    await coordinator.startup()
    supervisor = DeviceSupervisor(
        coordinator,
        DeadController(),
        ack_timeout_s=0.05,
        housekeeping_s=0.01,
        reconnect_min_s=0.01,
        reconnect_max_s=0.02,
    )
    await supervisor.start()
    try:
        await wait_for(lambda: supervisor.status.error_code == "DEVICE_UNREACHABLE")
        assert supervisor.status.connected is False
        await configure_a(coordinator)
        await coordinator.start_game()
        await advance_to(coordinator, clock, RED_1 + 100)
        await coordinator.ingest(make_obs(coordinator, MotionState.MOVE, track="track-1"))
        await coordinator.ingest(make_obs(coordinator, MotionState.MOVE, track="track-2"))
        result = coordinator.snapshot().result
        assert result is not None and result.reason == RoundEndReason.ALL_ELIMINATED
    finally:
        await supervisor.stop()
        await coordinator.shutdown()


@pytest.mark.asyncio
async def test_keepalive_refreshes_the_device_ttl_and_the_timer(make_coordinator, clock):
    coordinator = make_coordinator()
    await coordinator.startup()
    holder: dict = {}
    device = VirtualController(ttl_s=0.3, on_change=lambda s: holder["s"].report(s))
    supervisor = DeviceSupervisor(
        coordinator, device, housekeeping_s=0.01, keepalive_s=0.05, ack_timeout_s=0.2
    )
    holder["s"] = supervisor
    await supervisor.start()
    try:
        await wait_for(lambda: supervisor.status.connected)
        await configure_a(coordinator)
        await coordinator.start_game()
        await advance_to(coordinator, clock, GREEN_1 + 100)
        await wait_for(lambda: device.display and device.display.phase == GamePhase.GREEN)
        first_remaining = device.display.remaining_ms
        await asyncio.sleep(0.8)  # well past the 0.3 s TTL
        assert device.display.light == LightState.GREEN and device.error_code is None
        assert device.display.remaining_ms < first_remaining  # the timer keeps counting down
        assert device.sound_log == [SoundCue.GREEN]  # keep-alives are silent
    finally:
        await supervisor.stop()
        await coordinator.shutdown()


@pytest.mark.asyncio
async def test_device_updates_are_published_without_keepalive_spam(rig):
    coordinator, device, supervisor, clock = rig
    subscriber = coordinator.bus.subscribe()
    await configure_a(coordinator)
    await coordinator.start_game()
    await advance_to(coordinator, clock, GREEN_1 + 100)
    await wait_for(lambda: device.display and device.display.phase == GamePhase.GREEN)
    await settle(supervisor, device)
    types = []
    while not subscriber.queue.empty():
        types.append(subscriber.queue.get_nowait()["type"])
    assert "device.updated" in types
    last = coordinator.bus.last_sequence
    await asyncio.sleep(0.2)
    assert coordinator.bus.last_sequence == last  # idle device: no chatter


async def keep_bus_busy(bus, stop: asyncio.Event) -> None:
    """Like a live round: authoritative events arrive continuously, the queue never goes idle."""
    while not stop.is_set():
        bus.publish("system.error", SystemErrorData(code="busy", message="x", recoverable=True))
        await asyncio.sleep(0.005)


@pytest.mark.asyncio
async def test_link_restore_reconnects_while_events_keep_flowing(rig):
    """Regression: housekeeping used to run only when the queue was idle, so during a live round
    (continuous detection events) the supervisor never reconnected."""
    # housekeeping (0.05 s) is longer than the gap between events, exactly like production
    # (0.5 s housekeeping vs. detection events every ~0.1-0.2 s): the queue is never idle.
    coordinator, _, _, clock = rig
    holder: dict = {}
    device = VirtualController(on_change=lambda s: holder["s"].report(s))
    supervisor = DeviceSupervisor(
        coordinator,
        device,
        housekeeping_s=0.05,
        keepalive_s=60,
        reconnect_min_s=0.02,
        reconnect_max_s=0.05,
    )
    holder["s"] = supervisor
    await supervisor.start()
    stop = asyncio.Event()
    spammer = asyncio.create_task(keep_bus_busy(coordinator.bus, stop))
    try:
        await wait_for(lambda: supervisor.status.connected)
        await configure_a(coordinator)
        await coordinator.start_game()
        await advance_to(coordinator, clock, GREEN_1 + 100)
        await wait_for(lambda: device.display and device.display.phase == GamePhase.GREEN)

        device.set_link(False)
        await wait_for(lambda: not supervisor.status.connected)
        await asyncio.sleep(0.4)  # several attempts while the link is down
        device.set_link(True)
        await wait_for(lambda: supervisor.status.connected, timeout_s=2.0)
        assert device.display and device.display.phase == GamePhase.GREEN
    finally:
        stop.set()
        await spammer
        await supervisor.stop()


@pytest.mark.asyncio
async def test_keepalive_still_runs_while_events_keep_flowing(make_coordinator, clock):
    coordinator = make_coordinator()
    await coordinator.startup()
    holder: dict = {}
    device = VirtualController(ttl_s=0.3, on_change=lambda s: holder["s"].report(s))
    supervisor = DeviceSupervisor(
        coordinator, device, housekeeping_s=0.05, keepalive_s=0.05, ack_timeout_s=0.2
    )
    holder["s"] = supervisor
    await supervisor.start()
    stop = asyncio.Event()
    spammer = asyncio.create_task(keep_bus_busy(coordinator.bus, stop))
    try:
        await wait_for(lambda: supervisor.status.connected)
        await configure_a(coordinator)
        await coordinator.start_game()
        await advance_to(coordinator, clock, GREEN_1 + 100)
        await wait_for(lambda: device.display and device.display.phase == GamePhase.GREEN)
        await asyncio.sleep(0.8)  # well past the 0.3 s device TTL
        assert device.display.light == LightState.GREEN and device.error_code is None
    finally:
        stop.set()
        await spammer
        await supervisor.stop()
        await coordinator.shutdown()


@pytest.mark.asyncio
async def test_request_reconnect_skips_a_grown_backoff(make_coordinator, clock):
    """After a long outage the retry delay is large; the host pressing "restore" must not wait."""
    coordinator = make_coordinator()
    await coordinator.startup()
    holder: dict = {}
    device = VirtualController(on_change=lambda s: holder["s"].report(s))
    supervisor = DeviceSupervisor(
        coordinator,
        device,
        housekeeping_s=0.01,
        reconnect_min_s=0.05,
        reconnect_max_s=30.0,  # a long outage would otherwise mean a very long wait
    )
    holder["s"] = supervisor
    await supervisor.start()
    try:
        await wait_for(lambda: supervisor.status.connected)
        device.set_link(False)
        await wait_for(lambda: not supervisor.status.connected)
        await asyncio.sleep(1.0)  # 0.05, 0.1, 0.2, 0.4 ...: the next attempt is far away
        device.set_link(True)
        supervisor.request_reconnect()
        await wait_for(lambda: supervisor.status.connected, timeout_s=0.5)
    finally:
        await supervisor.stop()
        await coordinator.shutdown()
