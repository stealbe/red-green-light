"""RLCSI v1: the binary frame a CSI receiver sends to the host (serial or one UDP datagram).

All integers little-endian. ``firmware/esp32-csi/components/rlcsi_wire`` implements the same
layout in C; ``core/tests/test_csi_wire.py`` compiles it and compares bytes with this module.

    off size field
      0    4  magic "RLCS"
      4    1  version (1)
      5    1  flags: bit0 = first_word_invalid, other bits must be 0
      6    2  iq_len (bytes, u16)
      8    4  sequence (u32, wraps)
     12    8  device timestamp, microseconds (u64)
     20    6  sender MAC
     26    1  channel
     27    1  bandwidth MHz (20 / 40 / 80)
     28    1  rssi dBm (i8); a positive value means unknown (a real RSSI is <= 0)
     29    1  noise floor dBm (i8); -128 = unknown
     30    1  layout id (1 = lltf-20)
     31    1  reserved (0)
     32  n  iq (int8 pairs: imag, real)
   32+n  4  CRC-32 (IEEE, as zlib.crc32) of every preceding byte

A serial stream has no datagram boundaries, so ``WireStreamDecoder`` scans for the magic, checks
the length and the CRC, and resynchronises one byte at a time after any error. Text that firmware
logs share the UART with is skipped the same way.
"""

import struct
import zlib
from dataclasses import dataclass

from rlgl_core.contracts.csi import (
    LAYOUT_SUBCARRIERS,
    CSIFrame,
    CSILayout,
    CSIOrigin,
)

MAGIC = b"RLCS"
VERSION = 1
HEADER_SIZE = 32
CRC_SIZE = 4
MAX_IQ = 1024
NOISE_UNKNOWN = -128
FLAG_FIRST_WORD_INVALID = 0x01

_HEADER = struct.Struct("<4sBBHIQ6sBBbbBB")
assert _HEADER.size == HEADER_SIZE

LAYOUT_IDS: dict[int, CSILayout] = {1: CSILayout.LLTF_20}
_LAYOUT_ID_OF = {layout: ident for ident, layout in LAYOUT_IDS.items()}


class WireError(ValueError):
    """The bytes are not a valid RLCSI frame."""


@dataclass(frozen=True, slots=True)
class WireFrame:
    sequence: int
    device_timestamp_us: int
    sender_mac: bytes
    channel: int
    bandwidth_mhz: int
    rssi_dbm: int
    noise_floor_dbm: int
    layout_id: int
    iq: bytes
    first_word_invalid: bool = False


def encode_wire(frame: WireFrame) -> bytes:
    if len(frame.sender_mac) != 6:
        raise WireError("sender MAC must be 6 bytes")
    if len(frame.iq) > MAX_IQ:
        raise WireError("iq too long")
    flags = FLAG_FIRST_WORD_INVALID if frame.first_word_invalid else 0
    header = _HEADER.pack(
        MAGIC,
        VERSION,
        flags,
        len(frame.iq),
        frame.sequence & 0xFFFFFFFF,
        frame.device_timestamp_us,
        frame.sender_mac,
        frame.channel,
        frame.bandwidth_mhz,
        frame.rssi_dbm,
        frame.noise_floor_dbm,
        frame.layout_id,
        0,
    )
    body = header + frame.iq
    return body + struct.pack("<I", zlib.crc32(body))


def frame_length(header: bytes) -> int:
    """Total frame size from the first ``HEADER_SIZE`` bytes (raises ``WireError`` if invalid)."""
    if len(header) < HEADER_SIZE:
        raise WireError("short header")
    if header[:4] != MAGIC:
        raise WireError("bad magic")
    if header[4] != VERSION:
        raise WireError(f"unsupported version {header[4]}")
    (iq_len,) = struct.unpack_from("<H", header, 6)
    if iq_len > MAX_IQ:
        raise WireError("iq length out of range")
    return HEADER_SIZE + iq_len + CRC_SIZE


def decode_wire(data: bytes) -> WireFrame:
    total = frame_length(data[:HEADER_SIZE])
    if len(data) != total:
        raise WireError(f"expected {total} bytes, got {len(data)}")
    (crc,) = struct.unpack_from("<I", data, total - CRC_SIZE)
    if zlib.crc32(data[: total - CRC_SIZE]) != crc:
        raise WireError("CRC mismatch")
    _, _, flags, iq_len, seq, ts, mac, channel, bw, rssi, noise, layout_id, reserved = (
        _HEADER.unpack_from(data)
    )
    if flags & ~FLAG_FIRST_WORD_INVALID or reserved != 0:
        raise WireError("unknown flag or reserved bits set")
    return WireFrame(
        sequence=seq,
        device_timestamp_us=ts,
        sender_mac=mac,
        channel=channel,
        bandwidth_mhz=bw,
        rssi_dbm=rssi,
        noise_floor_dbm=noise,
        layout_id=layout_id,
        iq=bytes(data[HEADER_SIZE : HEADER_SIZE + iq_len]),
        first_word_invalid=bool(flags & FLAG_FIRST_WORD_INVALID),
    )


def to_csi_frame(
    wire: WireFrame,
    *,
    source_id: str,
    host_timestamp_ms: int,
    origin: CSIOrigin = CSIOrigin.MEASURED,
) -> CSIFrame:
    """Build the contract frame; raises ``WireError`` for values the contract rejects."""
    layout = LAYOUT_IDS.get(wire.layout_id)
    if layout is None:
        raise WireError(f"unknown layout id {wire.layout_id}")
    if len(wire.iq) != LAYOUT_SUBCARRIERS[layout] * 2:
        raise WireError("iq length does not match the layout")
    try:
        return CSIFrame(
            origin=origin,
            source_id=source_id,
            sequence=wire.sequence,
            device_timestamp_us=wire.device_timestamp_us,
            host_timestamp_ms=host_timestamp_ms,
            sender_mac=":".join(f"{b:02x}" for b in wire.sender_mac),
            channel=wire.channel,
            bandwidth_mhz=wire.bandwidth_mhz,  # type: ignore[arg-type]
            rssi_dbm=wire.rssi_dbm if wire.rssi_dbm <= 0 else None,
            noise_floor_dbm=None if wire.noise_floor_dbm == NOISE_UNKNOWN else wire.noise_floor_dbm,
            layout=layout,
            iq=wire.iq,
            first_word_invalid=wire.first_word_invalid,
        )
    except ValueError as exc:  # pydantic.ValidationError is a ValueError
        raise WireError(str(exc)) from exc


def from_csi_frame(frame: CSIFrame) -> WireFrame:
    """Inverse of ``to_csi_frame`` (used by tests, tools and the simulator's wire output)."""
    return WireFrame(
        sequence=frame.sequence,
        device_timestamp_us=frame.device_timestamp_us or 0,
        sender_mac=bytes(int(part, 16) for part in frame.sender_mac.split(":")),
        channel=frame.channel,
        bandwidth_mhz=frame.bandwidth_mhz,
        rssi_dbm=frame.rssi_dbm if frame.rssi_dbm is not None else 1,
        noise_floor_dbm=(
            frame.noise_floor_dbm if frame.noise_floor_dbm is not None else NOISE_UNKNOWN
        ),
        layout_id=_LAYOUT_ID_OF[frame.layout],
        iq=frame.iq,
        first_word_invalid=frame.first_word_invalid,
    )


class WireStreamDecoder:
    """Extracts frames from an arbitrary byte stream (serial). Never raises on bad input."""

    def __init__(self, max_buffer: int = 64 * 1024) -> None:
        self._buf = bytearray()
        self._max = max_buffer
        self.frames_ok = 0
        self.crc_errors = 0
        self.skipped_bytes = 0

    def feed(self, data: bytes) -> list[WireFrame]:
        self._buf += data
        out: list[WireFrame] = []
        while True:
            start = self._buf.find(MAGIC)
            if start < 0:
                # keep a possible partial magic at the tail
                keep = len(MAGIC) - 1
                drop = max(0, len(self._buf) - keep)
                self.skipped_bytes += drop
                del self._buf[:drop]
                break
            if start:
                self.skipped_bytes += start
                del self._buf[:start]
            if len(self._buf) < HEADER_SIZE:
                break
            try:
                total = frame_length(bytes(self._buf[:HEADER_SIZE]))
            except WireError:
                self._skip_one()
                continue
            if len(self._buf) < total:
                break
            try:
                out.append(decode_wire(bytes(self._buf[:total])))
            except WireError:
                self.crc_errors += 1
                self._skip_one()
                continue
            self.frames_ok += 1
            del self._buf[:total]
        if len(self._buf) > self._max:
            self.skipped_bytes += len(self._buf)
            self._buf.clear()
        return out

    def _skip_one(self) -> None:
        self.skipped_bytes += 1
        del self._buf[:1]
