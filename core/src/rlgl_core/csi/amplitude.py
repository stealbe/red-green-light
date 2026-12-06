"""CSIFrame -> amplitude vector of the 52 data subcarriers (the detector input)."""

import math

from rlgl_core.contracts.csi import CSIFrame, CSILayout

# lltf-20 stores subcarriers 0..+31 then -32..-1. Wi-Fi HT20 data subcarriers: -26..-1, +1..+26.
_DATA_INDICES = [*range(-26, 0), *range(1, 27)]


def _position(index: int) -> int:
    return index if index >= 0 else 64 + index


LLTF_20_DATA_POSITIONS = tuple(_position(i) for i in _DATA_INDICES)


def amplitudes(frame: CSIFrame) -> list[float]:
    if frame.layout is not CSILayout.LLTF_20:
        raise ValueError(f"layout {frame.layout.value} is not supported by the detector")
    pairs = frame.iq_pairs()
    amp = [math.hypot(re, im) for re, im in pairs]
    if frame.first_word_invalid:
        # The first 4 bytes (subcarriers 0 and +1) are invalid: borrow the neighbour for +1.
        amp[1] = amp[2]
    return [amp[p] for p in LLTF_20_DATA_POSITIONS]
