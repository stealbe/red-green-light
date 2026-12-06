"""Builds the configured CSI source (settings -> registry builders).

Nothing is registered unless ``CSI_SOURCE`` is set, so a default install behaves exactly as before.
"""

from collections.abc import Callable, Mapping
from typing import Protocol

from rlgl_core.contracts.enums import SourceMode
from rlgl_core.contracts.ports import CSIProvider

from providers.base import SourceProvider
from providers.csi.observer import CsiObservationProvider
from providers.csi.serial_source import SerialCsiProvider
from providers.csi.simulated import SimulatedCsiProvider
from providers.csi.udp_source import UdpCsiProvider

SessionClock = Callable[[], int]
ProviderBuilder = Callable[[SessionClock], SourceProvider]


class CsiSettings(Protocol):
    csi_source: str
    csi_serial_port: str
    csi_serial_baud: int
    csi_udp_host: str
    csi_udp_port: int


def csi_builders(settings: CsiSettings) -> Mapping[SourceMode, ProviderBuilder]:
    """serial / udp -> ``physical`` (real radio); simulated -> ``simulation`` (synthetic)."""
    kind = settings.csi_source
    if kind == "none":
        return {}

    def frames() -> tuple[SourceMode, CSIProvider]:
        if kind == "serial":
            return SourceMode.PHYSICAL, SerialCsiProvider(
                settings.csi_serial_port, baudrate=settings.csi_serial_baud
            )
        if kind == "udp":
            return SourceMode.PHYSICAL, UdpCsiProvider(settings.csi_udp_host, settings.csi_udp_port)
        if kind == "simulated":
            return SourceMode.SIMULATION, SimulatedCsiProvider()
        raise ValueError(f"unknown CSI_SOURCE '{kind}'")

    mode, probe = frames()  # validates the setting now, not at the first round
    del probe

    def build(clock: SessionClock) -> SourceProvider:
        return CsiObservationProvider(frames()[1], session_time_ms=clock)  # type: ignore[return-value]

    return {mode: build}
