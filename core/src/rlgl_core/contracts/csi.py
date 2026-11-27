from dataclasses import dataclass

from .base import Identifier, PositiveDurationMs, Sequence, TimestampMs, VersionedContract


class CSIFrameMetadata(VersionedContract):
    source_id: Identifier
    stream_id: Identifier
    sequence: Sequence
    capture_timestamp_ms: TimestampMs | None = None
    session_time_ms: TimestampMs | None = None
    tx_id: Identifier | None = None
    rx_id: Identifier | None = None
    center_frequency_hz: PositiveDurationMs | None = None
    bandwidth_hz: PositiveDurationMs | None = None
    subcarrier_indices: tuple[int, ...] | None = None
    shape: tuple[int, ...] | None = None
    dtype: str | None = None
    axis_order: tuple[str, ...] | None = None
    quality_flags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CSIFrame:
    metadata: CSIFrameMetadata
    payload: object
