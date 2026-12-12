from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from rlgl_core.contracts.enums import SourceMode

from providers.base import DatasetCatalog, DatasetInfo, SourceError, SourceProvider
from providers.csi.factory import CsiSettings, csi_builders
from providers.mock import MockProvider
from providers.replay import ReplayProvider, ScenarioCatalog

SessionClock = Callable[[], int]
ProviderBuilder = Callable[[SessionClock], SourceProvider]


class ProviderRegistry:
    """Builds providers by source mode. The only place that knows concrete providers."""

    def __init__(
        self,
        builders: Mapping[SourceMode, ProviderBuilder],
        catalogs: Sequence[DatasetCatalog] = (),
        preferred: SourceMode = SourceMode.MOCK,
    ) -> None:
        self._builders = dict(builders)
        self._catalogs = tuple(catalogs)
        self._preferred = preferred if preferred in self._builders else SourceMode.MOCK

    def modes(self) -> list[SourceMode]:
        """The source modes this build can open, in the order they were registered."""
        return list(self._builders)

    @property
    def preferred(self) -> SourceMode:
        """The source to open at startup: the configured CSI source if there is one, else mock."""
        return self._preferred

    def create(self, mode: SourceMode, session_time_ms: SessionClock) -> SourceProvider:
        builder = self._builders.get(mode)
        if builder is None:
            raise SourceError(
                409, "UNSUPPORTED_SOURCE", f"Source mode '{mode}' is not available in this build."
            )
        return builder(session_time_ms)

    def datasets(self) -> list[DatasetInfo]:
        return [info for catalog in self._catalogs for info in catalog.list()]


def default_registry(
    *,
    scenarios_dir: Path,
    mock_interval_s: float = 0.1,
    csi_settings: CsiSettings | None = None,
) -> ProviderRegistry:
    catalog = ScenarioCatalog(scenarios_dir)
    csi = csi_builders(csi_settings) if csi_settings is not None else {}
    return ProviderRegistry(
        {
            SourceMode.MOCK: lambda clock: MockProvider(
                session_time_ms=clock, interval_s=mock_interval_s
            ),
            SourceMode.REPLAY: lambda clock: ReplayProvider(catalog, session_time_ms=clock),
            **csi,
        },
        catalogs=(catalog,),
        # a CSI source given on the command line (launcher --serial/--udp/--simulated) is what the
        # operator wants: start with it
        preferred=next(iter(csi), SourceMode.MOCK),
    )
