"""Compile the firmware protocol core on the host and drive it with the Python contracts.

Skipped when no C++ compiler is available. Set RLGL_CXX to override (e.g. ``zig c++``).
"""

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
from rlgl_core.contracts.enums import GamePhase
from rlgl_core.contracts.hardware import (
    DeviceAck,
    DeviceCommand,
    DeviceDisplay,
    LightState,
    SoundCue,
)

FIRMWARE = Path(__file__).resolve().parents[3] / "firmware" / "esp32"


def find_compiler() -> list[str] | None:
    override = os.environ.get("RLGL_CXX")
    if override:
        return shlex.split(override, posix=os.name != "nt")
    for name in ("g++", "clang++", "c++"):
        if shutil.which(name):
            return [name]
    return None


COMPILER = find_compiler()
pytestmark = pytest.mark.skipif(COMPILER is None, reason="no C++ compiler available")


@pytest.fixture(scope="module")
def binary(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("firmware") / (
        "host_test.exe" if os.name == "nt" else "host_test"
    )
    command = [
        *COMPILER,
        "-std=c++17",
        "-O1",
        "-Wall",
        "-Wextra",
        str(FIRMWARE / "src" / "protocol.cpp"),
        str(FIRMWARE / "host" / "host_main.cpp"),
        "-o",
        str(out),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    return out


class Device:
    """The firmware core as a subprocess."""

    def __init__(self, binary: Path) -> None:
        self.process = subprocess.Popen(
            [str(binary)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def _talk(self, line: str, expect_reply: bool = True) -> str:
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()
        return self.process.stdout.readline().strip() if expect_reply else ""

    def send(self, command: DeviceCommand | str, now: int = 0) -> str:
        raw = command if isinstance(command, str) else command.model_dump_json(by_alias=True)
        return self._talk(f"CMD {now} {raw}")

    def ack(self, command: DeviceCommand, now: int = 0) -> DeviceAck:
        return DeviceAck.model_validate_json(self.send(command, now))

    def tick(self, now: int) -> None:
        self._talk(f"TICK {now}", expect_reply=False)

    def linkdown(self) -> None:
        self._talk("LINKDOWN", expect_reply=False)

    def state(self) -> dict:
        return json.loads(self._talk("STATE"))

    def cue(self) -> str:
        return self._talk("CUE")

    def close(self) -> None:
        self.process.stdin.close()
        self.process.wait(timeout=5)


@pytest.fixture
def device(binary):
    dev = Device(binary)
    yield dev
    dev.close()


def display_cmd(
    sequence: int,
    light=LightState.GREEN,
    phase=GamePhase.GREEN,
    cue=SoundCue.NONE,
    remaining: int | None = 1500,
    message: str | None = None,
    winner: str | None = None,
    command_id: str | None = None,
) -> DeviceCommand:
    return DeviceCommand(
        command_id=command_id or f"cmd-{sequence:06d}",
        session_id="session-1",
        sequence=sequence,
        type="display.set",
        data=DeviceDisplay(
            light=light,
            phase=phase,
            remaining_ms=remaining,
            sound_cue=cue,
            message=message,
            winner_id=winner,
        ),
    )


def test_python_command_is_applied_and_acknowledged_in_the_contract_format(device):
    ack = device.ack(display_cmd(1, cue=SoundCue.GREEN))
    assert (ack.status, ack.command_id, ack.sequence, ack.error_code) == (
        "applied",
        "cmd-000001",
        1,
        None,
    )
    state = device.state()
    assert state == {
        "hasDisplay": True,
        "light": "green",
        "phase": "green",
        "remainingMs": 1500,
        "message": "",
        "winnerId": "",
        "error": "",
    }
    assert device.cue() == "green"
    assert device.cue() == "none"  # consumed: a cue plays once


def test_all_lights_cues_and_finish_message_roundtrip(device):
    cases = [
        (LightState.RED, GamePhase.RED_GRACE, SoundCue.RED, "red"),
        (LightState.RED, GamePhase.FINISHED, SoundCue.VIOLATION, "violation"),
        (LightState.GREEN, GamePhase.FINISHED, SoundCue.FINISH, "finish"),
        (LightState.OFF, GamePhase.COUNTDOWN, SoundCue.NONE, "none"),
    ]
    for sequence, (light, phase, cue, cue_name) in enumerate(cases, start=1):
        message = "WINNER 2" if cue == SoundCue.FINISH else None
        winner = "2" if cue == SoundCue.FINISH else None
        assert (
            device.ack(display_cmd(sequence, light, phase, cue, 0, message, winner)).status
            == "applied"
        )
        state = device.state()
        assert (state["light"], state["phase"]) == (light.value, phase.value)
        assert device.cue() == cue_name
    assert (state["message"], state["winnerId"]) == ("", "")  # last case carries none
    device.ack(
        display_cmd(
            10, LightState.GREEN, GamePhase.FINISHED, SoundCue.FINISH, None, "WINNER 2", "2"
        )
    )
    state = device.state()
    assert (state["message"], state["winnerId"], state["remainingMs"]) == ("WINNER 2", "2", -1)


def test_duplicate_command_is_acknowledged_again_without_a_second_sound(device):
    command = display_cmd(1, cue=SoundCue.GREEN)
    first = device.send(command)
    assert device.cue() == "green"
    second = device.send(command)  # retransmission after a lost ack
    assert first == second
    assert device.cue() == "none"


def test_stale_and_invalid_commands_are_rejected_without_changing_the_display(device):
    device.ack(display_cmd(5, LightState.GREEN))
    stale = device.ack(display_cmd(4, LightState.RED, command_id="other"))
    assert (stale.status, stale.error_code) == ("rejected", "STALE_SEQUENCE")
    assert device.state()["light"] == "green"

    bad_light = '{"schemaVersion":1,"commandId":"x1","sequence":9,"type":"display.set","data":{"light":"blue","phase":"green"}}'
    rejected = DeviceAck.model_validate_json(device.send(bad_light))
    assert (rejected.status, rejected.error_code) == ("rejected", "INVALID_COMMAND")
    bad_type = '{"schemaVersion":1,"commandId":"x2","sequence":10,"type":"explode"}'
    assert DeviceAck.model_validate_json(device.send(bad_type)).status == "rejected"
    assert device.state()["light"] == "green"


@pytest.mark.parametrize(
    "line",
    ["", "not json", "{", '{"commandId":"a"}', '{"sequence":1}', '{"commandId":"","sequence":1}'],
)
def test_unacknowledgeable_lines_get_no_ack_and_no_crash(device, line):
    assert device.send(line) == "NOACK"
    assert device.state()["hasDisplay"] is False


def test_reset_clears_display_and_pending_sound(device):
    device.ack(display_cmd(1, cue=SoundCue.GREEN))
    reset = DeviceCommand(command_id="cmd-2", sequence=2, type="device.reset")
    assert device.ack(reset).status == "applied"
    assert device.state()["hasDisplay"] is False
    assert device.cue() == "none"


def test_commands_expire_into_the_safe_indication(device):
    device.ack(display_cmd(1, LightState.GREEN), now=0)  # host harness TTL is 1000 ms
    device.tick(900)
    assert device.state()["light"] == "green"
    device.tick(1001)
    state = device.state()
    assert (state["light"], state["error"], state["message"]) == (
        "off",
        "COMMAND_EXPIRED",
        "SIGNAL LOST",
    )
    assert state["phase"] == "green"  # the last known phase stays visible for the host
    assert device.cue() == "none"
    # a fresh command recovers and clears the error
    device.ack(display_cmd(2, LightState.RED, GamePhase.RED), now=2000)
    assert (device.state()["light"], device.state()["error"]) == ("red", "")


def test_keepalive_without_sound_prevents_expiry(device):
    device.ack(display_cmd(1, LightState.GREEN, cue=SoundCue.GREEN), now=0)
    device.cue()
    for sequence, now in enumerate(range(800, 5000, 800), start=2):
        device.ack(display_cmd(sequence), now=now)
        device.tick(now)
        assert device.cue() == "none"
        assert device.state()["light"] == "green"


def test_link_loss_goes_dark_and_silent(device):
    device.ack(display_cmd(1, LightState.GREEN, cue=SoundCue.GREEN))
    device.linkdown()
    state = device.state()
    assert (state["light"], state["error"]) == ("off", "LINK_DOWN")
    assert device.cue() == "none"


def test_an_unlit_device_does_not_expire(device):
    device.ack(display_cmd(1, LightState.OFF, GamePhase.COUNTDOWN), now=0)
    device.tick(60_000)
    assert device.state()["error"] == ""


def test_millis_wraparound_does_not_cause_a_false_expiry(device):
    near_wrap = 4_294_967_000
    device.ack(display_cmd(1, LightState.GREEN), now=near_wrap)
    device.tick(near_wrap + 500 - 2**32)  # millis() wrapped; only 500 ms have really passed
    assert device.state()["light"] == "green"


def test_strings_with_escapes_and_nested_data_are_parsed(device):
    raw = (
        '{"schemaVersion":1,"commandId":"cmd-esc","sessionId":"s \\"1\\"","sequence":3,'
        '"type":"display.set","data":{"light":"red","phase":"red","remainingMs":250,'
        '"soundCue":"none","message":"A \\"B\\" \\\\ C","winnerId":null}}'
    )
    ack = DeviceAck.model_validate_json(device.send(raw))
    assert ack.status == "applied"
    state = device.state()
    assert state["message"] == 'A "B" \\ C'
