"""Synthetic CSI generator. Every frame it makes has ``origin = synthetic``.

A teaching model, not a measurement: a static multipath channel (a few fixed paths) plus noise,
and, while ``moving`` is true, one extra reflection whose path length changes about 1.4 m/s.
It exists so the whole chain (providers, detector, game) can run without a radio. It says nothing
about how real Wi-Fi sensing performs.
"""

import cmath
import math
import random
from collections.abc import Callable

from rlgl_core.contracts.csi import CSIFrame, CSILayout, CSIOrigin

CARRIER_HZ = 2_437_000_000.0
SUBCARRIER_SPACING_HZ = 312_500.0
LIGHT_SPEED = 299_792_458.0
SCALE = 80.0  # amplitude 1.0 -> 80 counts: the int8 range leaves room for the moving person
SIM_MAC = "02:00:00:00:00:01"  # locally administered: obviously not a real device

# (relative amplitude, path length in metres)
_STATIC_PATHS = ((0.55, 4.0), (0.35, 6.1), (0.25, 7.3), (0.18, 9.4))


def _index(position: int) -> int:
    return position if position < 32 else position - 64


def _quantise(value: float) -> int:
    return max(-127, min(127, round(value)))


class SyntheticCsiGenerator:
    def __init__(
        self,
        *,
        seed: int = 1,
        rate_hz: float = 100.0,
        noise_sigma: float = 0.015,
        source_id: str = "sim-csi-1",
        host_clock_ms: Callable[[], int] = lambda: 0,
    ) -> None:
        self._rng = random.Random(seed)
        self._period_us = round(1_000_000 / rate_hz)
        self._sigma = noise_sigma
        self._source_id = source_id
        self._clock = host_clock_ms
        self._sequence = 0
        self._person_path_m = 8.0
        self._direction = 1.0
        self._dt = 1.0 / rate_hz
        self.moving = False

    def next_frame(self) -> CSIFrame:
        if self.moving:
            self._person_path_m += self._direction * 1.4 * self._dt * 2
            if not 5.0 < self._person_path_m < 12.0:
                self._direction *= -1
        samples: list[complex] = []
        for position in range(64):
            index = _index(position)
            if index == 0 or abs(index) > 26:
                samples.append(0j)  # null subcarriers carry no signal
                continue
            f = CARRIER_HZ + index * SUBCARRIER_SPACING_HZ
            h = sum(a * cmath.exp(-2j * math.pi * f * d / LIGHT_SPEED) for a, d in _STATIC_PATHS)
            if self.moving:
                h += 0.3 * cmath.exp(-2j * math.pi * f * self._person_path_m / LIGHT_SPEED)
            h += complex(self._rng.gauss(0, self._sigma), self._rng.gauss(0, self._sigma))
            samples.append(h)
        iq = bytearray()
        for h in samples:
            iq.append(_quantise(h.imag * SCALE) & 0xFF)
            iq.append(_quantise(h.real * SCALE) & 0xFF)
        frame = CSIFrame(
            origin=CSIOrigin.SYNTHETIC,
            source_id=self._source_id,
            sequence=self._sequence,
            device_timestamp_us=self._sequence * self._period_us,
            host_timestamp_ms=self._clock(),
            sender_mac=SIM_MAC,
            channel=6,
            bandwidth_mhz=20,
            rssi_dbm=-48,
            noise_floor_dbm=-95,
            layout=CSILayout.LLTF_20,
            iq=bytes(iq),
        )
        self._sequence += 1
        return frame
