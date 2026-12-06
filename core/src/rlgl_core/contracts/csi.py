"""CSI Data Contract: the one frame structure every CSI source produces.

ESP32 (serial / UDP), the simulator, a recording replay and, later, an experimental router all
produce exactly this ``CSIFrame``; nothing downstream may depend on which one it came from, except
through ``origin``.

``origin`` separates data that was *measured* by a radio from data that was *synthesised* by
software. It is mandatory on every frame, on every recording header, and it decides where a
recording may be stored (see ``rlgl_core.csi.recording``). Synthetic data must never be presented
as a measurement.
"""

import re
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, field_validator, model_validator

from .base import Identifier, TimestampMs, VersionedContract

MAC_PATTERN = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$")

SequenceU32 = Annotated[int, Field(ge=0, le=0xFFFFFFFF, strict=True)]


class CSIOrigin(StrEnum):
    MEASURED = "measured"
    SYNTHETIC = "synthetic"


class CSILayout(StrEnum):
    """How ``iq`` is organised. New layouts are added here; unknown ones are never guessed.

    ``lltf-20``: legacy long training field, 20 MHz: 64 subcarriers in the order
    0..+31, -32..-1 (Espressif ``wifi_csi_info_t`` for non-HT / HT20 packets).
    """

    LLTF_20 = "lltf-20"


LAYOUT_SUBCARRIERS: dict[CSILayout, int] = {CSILayout.LLTF_20: 64}


class CSIFrame(VersionedContract):
    """One channel measurement.

    ``iq`` holds signed 8-bit pairs ``[imag0, real0, imag1, real1, ...]`` (the order ESP32 reports;
    simulated sources quantise to the same format so the structures are identical).
    """

    model_config = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

    origin: CSIOrigin
    source_id: Identifier
    sequence: SequenceU32
    # Sender-side clock in microseconds (ESP32 ``rx_ctrl.timestamp``); wraps on the device.
    device_timestamp_us: Annotated[int, Field(ge=0, strict=True)] | None = None
    # When the host received the frame (unix ms). Assigned by the provider, not by the device.
    host_timestamp_ms: TimestampMs
    sender_mac: str
    channel: Annotated[int, Field(ge=1, le=233, strict=True)]
    bandwidth_mhz: Literal[20, 40, 80]
    rssi_dbm: Annotated[int, Field(ge=-127, le=0, strict=True)] | None = None
    noise_floor_dbm: Annotated[int, Field(ge=-127, le=0, strict=True)] | None = None
    layout: CSILayout = CSILayout.LLTF_20
    iq: bytes
    # ESP32: the first four bytes of the buffer are invalid (hardware limitation).
    first_word_invalid: bool = False

    @field_validator("sender_mac")
    @classmethod
    def _mac(cls, value: str) -> str:
        value = value.lower()
        if not MAC_PATTERN.match(value):
            raise ValueError("senderMac must look like aa:bb:cc:dd:ee:ff")
        return value

    @model_validator(mode="after")
    def _iq_matches_layout(self) -> Self:
        expected = LAYOUT_SUBCARRIERS[self.layout] * 2
        if len(self.iq) != expected:
            raise ValueError(
                f"iq must be {expected} bytes for layout {self.layout.value}, got {len(self.iq)}"
            )
        return self

    @property
    def subcarriers(self) -> int:
        return len(self.iq) // 2

    def iq_pairs(self) -> list[tuple[int, int]]:
        """Return ``(real, imag)`` per subcarrier as signed integers."""
        signed = [b - 256 if b > 127 else b for b in self.iq]
        return [(signed[i + 1], signed[i]) for i in range(0, len(signed), 2)]


__all__ = [
    "LAYOUT_SUBCARRIERS",
    "MAC_PATTERN",
    "CSIFrame",
    "CSILayout",
    "CSIOrigin",
]
