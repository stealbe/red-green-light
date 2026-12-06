"""The firmware's C encoder must produce exactly the bytes the Python decoder expects.

Compiles firmware/esp32-csi/components/rlcsi_wire on the host (no ESP-IDF needed). Skipped when no
C compiler is available; set RLGL_CC to override, e.g. ``uv run --with ziglang python -m ziglang cc``.
"""

import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from rlgl_core.csi.wire import (
    NOISE_UNKNOWN,
    WireFrame,
    decode_wire,
    encode_wire,
    to_csi_frame,
)

ROOT = Path(__file__).resolve().parents[2] / "firmware" / "esp32-csi"


def find_compiler() -> list[str] | None:
    override = os.environ.get("RLGL_CC")
    if override:
        return shlex.split(override, posix=os.name != "nt")
    for name in ("gcc", "clang", "cc"):
        if shutil.which(name):
            return [name]
    return None


COMPILER = find_compiler()
pytestmark = pytest.mark.skipif(COMPILER is None, reason="no C compiler available")


@pytest.fixture(scope="module")
def binary(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("rlcsi") / (
        "wire_golden.exe" if os.name == "nt" else "wire_golden"
    )
    command = [
        *COMPILER,
        "-std=c11",
        "-O1",
        "-Wall",
        "-Wextra",
        "-Werror",
        f"-I{ROOT / 'components' / 'rlcsi_wire' / 'include'}",
        str(ROOT / "components" / "rlcsi_wire" / "rlcsi_wire.c"),
        str(ROOT / "host" / "wire_golden.c"),
        "-o",
        str(out),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    return out


def run(binary: Path, case: str) -> bytes:
    result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, f"harness exit {result.returncode}"
    return bytes.fromhex(result.stdout.strip())


IQ = bytes((i * 3 - 100) & 0xFF for i in range(128))


def expected(**overrides) -> WireFrame:
    values = {
        "sequence": 0xFFFFFFF0,
        "device_timestamp_us": 0x0102030405060708,
        "sender_mac": bytes([0x1A, 0, 0, 0, 0, 0x2B]),
        "channel": 11,
        "bandwidth_mhz": 20,
        "rssi_dbm": -57,
        "noise_floor_dbm": -96,
        "layout_id": 1,
        "iq": IQ,
        "first_word_invalid": True,
    }
    values.update(overrides)
    return WireFrame(**values)


def test_c_encoder_is_byte_identical_to_python(binary: Path) -> None:
    assert run(binary, "full") == encode_wire(expected())


def test_c_encoder_unknown_values_match_python(binary: Path) -> None:
    wire = expected(rssi_dbm=1, noise_floor_dbm=NOISE_UNKNOWN, first_word_invalid=False)
    data = run(binary, "unknown")
    assert data == encode_wire(wire)
    frame = to_csi_frame(decode_wire(data), source_id="fw", host_timestamp_ms=1)
    assert frame.rssi_dbm is None and frame.noise_floor_dbm is None


def test_a_frame_from_the_firmware_decodes_into_the_contract(binary: Path) -> None:
    frame = to_csi_frame(decode_wire(run(binary, "full")), source_id="fw", host_timestamp_ms=7)
    assert frame.sequence == 0xFFFFFFF0
    assert frame.sender_mac == "1a:00:00:00:00:2b"
    assert (frame.channel, frame.bandwidth_mhz, frame.rssi_dbm, frame.noise_floor_dbm) == (
        11,
        20,
        -57,
        -96,
    )
    assert frame.first_word_invalid and frame.iq == IQ
