"""CSI frame providers (serial, UDP, simulator, recording) and the detector adapter.

Everything runs without hardware: serial uses a fake port object, UDP uses the loopback interface.
"""

import asyncio
import socket
from pathlib import Path
from types import SimpleNamespace

import pytest
from rlgl_core.contracts.csi import CSIFrame, CSIOrigin
from rlgl_core.contracts.enums import MotionState, ObservationQuality, SourceMode
from rlgl_core.contracts.sources import SessionContext, SourceConfig
from rlgl_core.csi.recording import RecordingStore
from rlgl_core.csi.simulator import SyntheticCsiGenerator
from rlgl_core.csi.wire import encode_wire, from_csi_frame

from providers.base import SourceError
from providers.csi import (
    CsiObservationProvider,
    RecordingCsiProvider,
    SerialCsiProvider,
    SimulatedCsiProvider,
    UdpCsiProvider,
    csi_builders,
)

CONFIG = SourceConfig(source_id="csi-test", mode=SourceMode.PHYSICAL)
CONTEXT = SessionContext(session_id="s1", generation=1)


def synthetic_frames(still: int, moving: int, seed: int = 4) -> list[CSIFrame]:
    generator = SyntheticCsiGenerator(seed=seed)
    frames = [generator.next_frame() for _ in range(still)]
    generator.moving = True
    return frames + [generator.next_frame() for _ in range(moving)]


def as_measured(frame: CSIFrame) -> CSIFrame:
    return frame.model_copy(update={"origin": CSIOrigin.MEASURED})


async def take(provider, count: int) -> list[CSIFrame]:
    out: list[CSIFrame] = []
    async with asyncio.timeout(5):
        async for frame in provider.stream(CONTEXT):
            out.append(frame)
            if len(out) == count:
                break
    return out


# --- UDP ---------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_udp_keeps_every_field_and_counts_garbage_and_gaps() -> None:
    provider = UdpCsiProvider("127.0.0.1", 0)
    await provider.open(CONFIG)
    try:
        sent = [as_measured(f) for f in synthetic_frames(3, 0)]
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        target = ("127.0.0.1", provider.port)
        sender.sendto(encode_wire(from_csi_frame(sent[0])), target)
        sender.sendto(b"garbage", target)
        sender.sendto(encode_wire(from_csi_frame(sent[2])), target)  # frame 1 is lost
        sender.close()
        got = await take(provider, 2)
    finally:
        await provider.close()
    for original, received in zip((sent[0], sent[2]), got, strict=True):
        assert received.origin is CSIOrigin.MEASURED
        assert received.sequence == original.sequence
        assert received.device_timestamp_us == original.device_timestamp_us
        assert received.sender_mac == original.sender_mac
        assert (received.channel, received.bandwidth_mhz) == (6, 20)
        assert (received.rssi_dbm, received.noise_floor_dbm) == (-48, -95)
        assert received.iq == original.iq  # raw I/Q untouched
        assert received.host_timestamp_ms > 0
    assert (provider.stats.received, provider.stats.bad, provider.stats.lost) == (2, 1, 1)


@pytest.mark.asyncio
async def test_udp_reports_a_busy_port_as_a_source_error() -> None:
    first = UdpCsiProvider("127.0.0.1", 0)
    await first.open(CONFIG)
    try:
        second = UdpCsiProvider("127.0.0.1", first.port)
        with pytest.raises(SourceError) as error:
            await second.open(CONFIG)
        assert error.value.code == "CSI_UDP_UNAVAILABLE"
    finally:
        await first.close()


# --- serial ------------------------------------------------------------------------------------


class FakePort:
    """Hands out the stream in awkward chunks, with boot-log noise in front."""

    def __init__(self, data: bytes) -> None:
        self._chunks = [data[i : i + 37] for i in range(0, len(data), 37)]
        self.closed = False
        self.in_waiting = 0

    def read(self, size: int = 1) -> bytes:
        if self._chunks:
            return self._chunks.pop(0)
        return b""

    def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_serial_decodes_a_noisy_chunked_stream() -> None:
    sent = [as_measured(f) for f in synthetic_frames(4, 0)]
    stream = b"ets Jun  8 2016\r\n" + b"".join(encode_wire(from_csi_frame(f)) for f in sent)
    port = FakePort(stream)
    opened: dict = {}

    def opener(name: str, baud: int, **kwargs):
        opened.update(name=name, baud=baud, **kwargs)
        return port

    provider = SerialCsiProvider("COM7", baudrate=921_600, opener=opener)
    await provider.open(CONFIG)
    try:
        got = await take(provider, 4)
    finally:
        await provider.close()
    assert [f.sequence for f in got] == [0, 1, 2, 3]
    assert [f.iq for f in got] == [f.iq for f in sent]
    assert opened["name"] == "COM7" and opened["baud"] == 921_600
    assert port.closed


@pytest.mark.asyncio
async def test_serial_open_failure_is_a_clear_source_error() -> None:
    import serial

    def opener(*_a, **_k):
        raise serial.SerialException("could not open port 'COM9'")

    with pytest.raises(SourceError) as error:
        await SerialCsiProvider("COM9", opener=opener).open(CONFIG)
    assert (error.value.status, error.value.code) == (503, "CSI_SERIAL_UNAVAILABLE")
    with pytest.raises(SourceError) as missing:
        await SerialCsiProvider("").open(CONFIG)
    assert missing.value.code == "CSI_NOT_CONFIGURED"


# --- simulator and recording -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_simulated_source_is_labelled_synthetic() -> None:
    provider = SimulatedCsiProvider(rate_hz=200)
    assert "SYNTHETIC" in provider.describe()
    await provider.open(CONFIG)
    try:
        got = await take(provider, 5)
    finally:
        await provider.close()
    assert all(f.origin is CSIOrigin.SYNTHETIC for f in got)
    assert [f.sequence for f in got] == [0, 1, 2, 3, 4]


@pytest.mark.asyncio
async def test_recording_replay_is_lossless_and_keeps_the_origin(tmp_path: Path) -> None:
    store = RecordingStore(tmp_path)
    frames = synthetic_frames(30, 10)
    with store.create(CSIOrigin.SYNTHETIC, "demo.jsonl") as writer:
        for frame in frames:
            writer.write(frame)
    provider = RecordingCsiProvider(store.path_for(CSIOrigin.SYNTHETIC, "demo.jsonl"), speed=0)
    await provider.open(CONFIG)
    try:
        got = [f async for f in provider.stream(CONTEXT)]  # ends when the file ends
    finally:
        await provider.close()
    assert got == frames
    assert provider.origin is CSIOrigin.SYNTHETIC and "synthetic" in provider.describe()


@pytest.mark.asyncio
async def test_a_broken_recording_fails_at_open(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text("nope\n", encoding="utf-8")
    with pytest.raises(SourceError) as error:
        await RecordingCsiProvider(path).open(CONFIG)
    assert error.value.code == "INVALID_RECORDING"


# --- detector adapter ---------------------------------------------------------------------------


def write_recording(tmp_path: Path, frames: list[CSIFrame], origin: CSIOrigin) -> Path:
    store = RecordingStore(tmp_path)
    with store.create(origin, "run.jsonl") as writer:
        for frame in frames:
            writer.write(frame)
    return store.path_for(origin, "run.jsonl")


async def observe(provider, count: int | None = None) -> list:
    observer = CsiObservationProvider(provider, session_time_ms=lambda: 0, source_id="csi-obs")
    await observer.open(CONFIG)
    try:
        await observer.calibrate()
        out = []
        async with asyncio.timeout(10):
            async for observation in observer.stream(CONTEXT):
                out.append(observation)
                if count is not None and len(out) >= count:
                    break
        return out
    finally:
        await observer.close()


@pytest.mark.asyncio
async def test_observer_turns_frames_into_zone_observations(tmp_path: Path) -> None:
    frames = synthetic_frames(150 + 60, 80)
    path = write_recording(tmp_path, frames, CSIOrigin.SYNTHETIC)
    observations = await observe(RecordingCsiProvider(path, speed=0))
    motions = [o.motion for o in observations]
    assert motions[0] is MotionState.STILL and motions[-1] is MotionState.MOVE
    assert all(o.source_id == "csi-obs" and o.scope.value == "zone" for o in observations)
    assert [o.sequence for o in observations] == list(range(1, len(observations) + 1))
    assert all(o.quality is ObservationQuality.VALID for o in observations if o.motion != "unknown")


@pytest.mark.asyncio
async def test_sources_are_interchangeable_same_frames_same_decisions(tmp_path: Path) -> None:
    """The detector cannot tell a recording from a UDP stream or a serial port."""
    frames = [as_measured(f) for f in synthetic_frames(150 + 50, 60)]
    path = write_recording(tmp_path, frames, CSIOrigin.MEASURED)
    from_recording = [o.motion for o in await observe(RecordingCsiProvider(path, speed=0))]

    stream = b"".join(encode_wire(from_csi_frame(f)) for f in frames)
    from_serial = [
        o.motion
        for o in await observe(
            SerialCsiProvider("COM1", opener=lambda *_a, **_k: FakePort(stream)),
            count=len(from_recording),  # a serial port never "ends"
        )
    ]

    udp = UdpCsiProvider("127.0.0.1", 0)
    observer = CsiObservationProvider(udp, session_time_ms=lambda: 0)
    await observer.open(CONFIG)
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for frame in frames:
        sender.sendto(encode_wire(from_csi_frame(frame)), ("127.0.0.1", udp.port))
        # Let the loop read each datagram: a burst of 200 would overflow the kernel receive buffer
        # on Linux (default ~208 KB, each datagram costs far more than its payload) and lose frames.
        await asyncio.sleep(0)
    sender.close()
    await observer.calibrate()
    from_udp = []
    async with asyncio.timeout(10):
        async for observation in observer.stream(CONTEXT):
            from_udp.append(observation.motion)
            if len(from_udp) == len(from_recording):
                break
    await observer.close()

    assert from_recording and from_serial == from_recording
    assert from_udp == from_recording


@pytest.mark.asyncio
async def test_calibration_without_frames_fails_loudly() -> None:
    udp = UdpCsiProvider("127.0.0.1", 0)
    observer = CsiObservationProvider(udp, session_time_ms=lambda: 0, calibration_timeout_s=0.2)
    await observer.open(CONFIG)
    try:
        with pytest.raises(SourceError) as error:
            await observer.calibrate()
        assert error.value.code == "CALIBRATION_FAILED"
    finally:
        await observer.close()


@pytest.mark.asyncio
async def test_a_source_that_switches_origin_is_rejected(tmp_path: Path) -> None:
    class Mixed:
        capabilities = SimpleNamespace()

        async def open(self, config):
            pass

        async def calibrate(self):
            pass

        async def close(self):
            pass

        async def stream(self, context):
            for frame in synthetic_frames(10, 0):
                yield frame
            yield as_measured(synthetic_frames(1, 0)[0])

    observer = CsiObservationProvider(
        Mixed(),  # type: ignore[arg-type]
        session_time_ms=lambda: 0,
        calibration_frames=5,
    )
    await observer.open(CONFIG)
    await observer.calibrate()
    with pytest.raises(SourceError) as error:
        async for _ in observer.stream(CONTEXT):
            pass
    assert error.value.code == "MIXED_CSI_ORIGIN"


# --- configuration ------------------------------------------------------------------------------


def settings(**values):
    base = dict(
        csi_source="none",
        csi_serial_port="",
        csi_serial_baud=921_600,
        csi_udp_host="127.0.0.1",
        csi_udp_port=0,
    )
    return SimpleNamespace(**{**base, **values})


def test_nothing_is_registered_by_default() -> None:
    assert csi_builders(settings()) == {}


def test_serial_and_udp_are_physical_simulation_is_simulation() -> None:
    assert set(csi_builders(settings(csi_source="serial"))) == {SourceMode.PHYSICAL}
    assert set(csi_builders(settings(csi_source="udp"))) == {SourceMode.PHYSICAL}
    builders = csi_builders(settings(csi_source="simulated"))
    assert set(builders) == {SourceMode.SIMULATION}
    provider = builders[SourceMode.SIMULATION](lambda: 0)
    assert "SYNTHETIC" in provider.describe()


def test_an_unknown_source_is_rejected_at_startup() -> None:
    with pytest.raises(ValueError):
        csi_builders(settings(csi_source="bluetooth"))
