import json
import struct
from pathlib import Path

import pytest
from pydantic import ValidationError

from rlgl_core.contracts.csi import CSIFrame, CSIOrigin
from rlgl_core.csi.amplitude import amplitudes
from rlgl_core.csi.recording import (
    CsiRecordingWriter,
    RecordingError,
    RecordingStore,
    open_recording,
)
from rlgl_core.csi.simulator import SyntheticCsiGenerator
from rlgl_core.csi.wire import (
    HEADER_SIZE,
    MAGIC,
    WireError,
    WireFrame,
    WireStreamDecoder,
    decode_wire,
    encode_wire,
    from_csi_frame,
    to_csi_frame,
)


def make_frame(**overrides) -> CSIFrame:
    values = {
        "origin": "measured",
        "source_id": "esp32-rx-1",
        "sequence": 5,
        "device_timestamp_us": 123_456,
        "host_timestamp_ms": 1_700_000_000_000,
        "sender_mac": "AA:BB:CC:DD:EE:01",
        "channel": 6,
        "bandwidth_mhz": 20,
        "rssi_dbm": -52,
        "noise_floor_dbm": -96,
        "iq": bytes(range(128)),
    }
    values.update(overrides)
    return CSIFrame(**values)


def wire_of(frame: CSIFrame) -> WireFrame:
    return from_csi_frame(frame)


def test_frame_keeps_every_required_field_and_normalises_the_mac() -> None:
    frame = make_frame()
    assert frame.sender_mac == "aa:bb:cc:dd:ee:01"
    assert (frame.sequence, frame.rssi_dbm, frame.channel, frame.bandwidth_mhz) == (5, -52, 6, 20)
    assert frame.device_timestamp_us == 123_456 and frame.host_timestamp_ms > 0
    assert frame.subcarriers == 64
    assert len(frame.iq) == 128


@pytest.mark.parametrize(
    "bad",
    [
        {"sender_mac": "not-a-mac"},
        {"iq": b"\x00" * 10},
        {"channel": 0},
        {"bandwidth_mhz": 30},
        {"rssi_dbm": 10},
        {"sequence": 2**32},
        {"origin": "real"},
    ],
)
def test_frame_rejects_invalid_values(bad: dict) -> None:
    with pytest.raises(ValidationError):
        make_frame(**bad)


def test_iq_pairs_are_signed_and_imaginary_comes_first() -> None:
    iq = bytearray(128)
    iq[0], iq[1] = 0xFF, 0x03  # imag = -1, real = 3
    assert make_frame(iq=bytes(iq)).iq_pairs()[0] == (3, -1)


def test_json_round_trip_keeps_raw_iq() -> None:
    frame = make_frame()
    again = CSIFrame.model_validate_json(frame.model_dump_json(by_alias=True))
    assert again == frame
    assert json.loads(frame.model_dump_json(by_alias=True))["origin"] == "measured"


def test_amplitudes_pick_the_52_data_subcarriers_and_handle_first_word() -> None:
    iq = bytearray(128)
    for position in range(64):
        iq[2 * position + 1] = 10  # real = 10 everywhere, imag = 0
    iq[2], iq[3] = 0, 0  # subcarrier +1 is zeroed by the hardware bug
    amp = amplitudes(make_frame(iq=bytes(iq), first_word_invalid=True))
    assert len(amp) == 52
    assert all(a == 10.0 for a in amp)  # +1 was borrowed from +2


# --- wire format -----------------------------------------------------------


def test_wire_round_trip() -> None:
    wire = wire_of(make_frame(first_word_invalid=True))
    data = encode_wire(wire)
    assert len(data) == HEADER_SIZE + 128 + 4 and data[:4] == MAGIC
    assert decode_wire(data) == wire
    frame = to_csi_frame(decode_wire(data), source_id="x", host_timestamp_ms=1)
    assert frame.first_word_invalid and frame.origin is CSIOrigin.MEASURED
    assert frame.sender_mac == "aa:bb:cc:dd:ee:01" and frame.noise_floor_dbm == -96


def test_wire_header_layout_is_stable() -> None:
    data = encode_wire(wire_of(make_frame(sequence=0x01020304, rssi_dbm=-52)))
    assert data[4] == 1  # version
    assert struct.unpack_from("<H", data, 6)[0] == 128
    assert struct.unpack_from("<I", data, 8)[0] == 0x01020304
    assert struct.unpack_from("<Q", data, 12)[0] == 123_456
    assert data[20:26] == bytes.fromhex("aabbccddee01")
    assert (data[26], data[27]) == (6, 20)
    assert struct.unpack_from("<b", data, 28)[0] == -52
    assert data[30] == 1


def test_wire_unknown_rssi_and_noise_floor() -> None:
    wire = wire_of(make_frame(rssi_dbm=None, noise_floor_dbm=None))
    frame = to_csi_frame(decode_wire(encode_wire(wire)), source_id="x", host_timestamp_ms=1)
    assert frame.rssi_dbm is None and frame.noise_floor_dbm is None


def test_wire_rejects_corruption() -> None:
    data = bytearray(encode_wire(wire_of(make_frame())))
    flipped = bytearray(data)
    flipped[40] ^= 0xFF
    with pytest.raises(WireError, match="CRC"):
        decode_wire(bytes(flipped))
    with pytest.raises(WireError):
        decode_wire(bytes(data[:-1]))
    bad_version = bytearray(data)
    bad_version[4] = 9
    with pytest.raises(WireError, match="version"):
        decode_wire(bytes(bad_version))


def test_stream_decoder_resyncs_after_noise_truncation_and_split_reads() -> None:
    frames = [encode_wire(wire_of(make_frame(sequence=n))) for n in range(4)]
    stream = b"boot log line\r\n" + frames[0] + b"RLC" + frames[1][:50] + frames[2] + frames[3]
    decoder = WireStreamDecoder()
    got: list[int] = []
    for i in range(0, len(stream), 7):  # arbitrary chunking, like a serial port
        got += [w.sequence for w in decoder.feed(stream[i : i + 7])]
    # Frame 1 is truncated by frame 2 starting inside it: it is lost, the rest survive.
    assert got == [0, 2, 3]
    assert decoder.frames_ok == 3 and decoder.skipped_bytes > 0


def test_stream_decoder_survives_garbage_without_growing() -> None:
    decoder = WireStreamDecoder(max_buffer=1024)
    for _ in range(100):
        assert decoder.feed(b"\x00\xffRLCS" + bytes(range(200))) == []
    assert decoder._buf.__len__() <= 1024


# --- recording -------------------------------------------------------------


def test_recording_round_trip_preserves_frames(tmp_path: Path) -> None:
    store = RecordingStore(tmp_path)
    frames = [make_frame(sequence=n) for n in range(3)]
    with store.create(CSIOrigin.MEASURED, "lab.jsonl", device={"board": "esp32-s3"}) as writer:
        for frame in frames:
            writer.write(frame)
    assert store.list(CSIOrigin.MEASURED) == ["lab.jsonl"] and store.list(CSIOrigin.SYNTHETIC) == []
    opened = store.open(CSIOrigin.MEASURED, "lab.jsonl")
    assert (
        opened.header.origin is CSIOrigin.MEASURED and opened.header.device["board"] == "esp32-s3"
    )
    assert list(opened.frames) == frames


def test_synthetic_and_measured_cannot_be_mixed(tmp_path: Path) -> None:
    store = RecordingStore(tmp_path)
    measured, synthetic = make_frame(), SyntheticCsiGenerator().next_frame()
    with store.create(CSIOrigin.SYNTHETIC, "sim.jsonl") as writer:
        writer.write(synthetic)
        with pytest.raises(RecordingError, match="refusing"):
            writer.write(measured)
    # A writer cannot be pointed at the other origin's directory...
    with pytest.raises(RecordingError, match="cannot live"):
        CsiRecordingWriter(tmp_path / "measured" / "x.jsonl", CSIOrigin.SYNTHETIC)
    # ...and a synthetic file moved into measured/ is refused on reading.
    (tmp_path / "measured").mkdir()
    moved = tmp_path / "measured" / "sim.jsonl"
    moved.write_bytes((tmp_path / "synthetic" / "sim.jsonl").read_bytes())
    with pytest.raises(RecordingError, match="cannot live"):
        open_recording(moved)


def test_a_foreign_frame_inside_a_recording_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "mixed.jsonl"
    with CsiRecordingWriter(path, CSIOrigin.MEASURED) as writer:
        writer.write(make_frame())
    line = json.loads(make_frame().model_dump_json(by_alias=True))
    line["origin"] = "synthetic"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "frame", **line}) + "\n")
    with pytest.raises(RecordingError, match="synthetic frame in a measured"):
        list(open_recording(path).frames)


def test_recording_names_and_overwrite_are_guarded(tmp_path: Path) -> None:
    store = RecordingStore(tmp_path)
    for name in ("../x.jsonl", "a/b.jsonl", "x.txt", ".hidden.jsonl"):
        with pytest.raises(RecordingError):
            store.path_for(CSIOrigin.MEASURED, name)
    store.create(CSIOrigin.MEASURED, "a.jsonl").close()
    with pytest.raises(FileExistsError):
        store.create(CSIOrigin.MEASURED, "a.jsonl")


def test_invalid_recordings_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text("not json\n", encoding="utf-8")
    with pytest.raises(RecordingError, match="header"):
        open_recording(path)


def test_simulator_is_deterministic_and_marked_synthetic() -> None:
    a, b = SyntheticCsiGenerator(seed=3), SyntheticCsiGenerator(seed=3)
    first = [a.next_frame() for _ in range(5)]
    assert first == [b.next_frame() for _ in range(5)]
    assert all(f.origin is CSIOrigin.SYNTHETIC for f in first)
    assert [f.sequence for f in first] == [0, 1, 2, 3, 4]
    assert first[1].device_timestamp_us == 10_000
    assert first[0].sender_mac.startswith("02:")  # locally administered, not a real vendor MAC
