"""The source the server starts with, and the sources the panel can offer.

A CSI source given to the launcher (--serial / --udp / --simulated) must be the one the game uses,
not just registered next to the mock source (it was: the panel offered only mock and replay).
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from rlgl_core.contracts.enums import SourceMode
from rlgl_core.contracts.sources import SourceStatus

from main import create_app
from providers.registry import ProviderRegistry, default_registry


def csi(**values):
    base = dict(
        csi_source="none",
        csi_serial_port="",
        csi_serial_baud=921_600,
        csi_udp_host="127.0.0.1",
        csi_udp_port=0,
    )
    return SimpleNamespace(**{**base, **values})


def test_without_a_csi_source_the_mock_is_preferred(tmp_path) -> None:
    registry = default_registry(scenarios_dir=tmp_path, csi_settings=csi())
    assert registry.preferred is SourceMode.MOCK
    assert registry.modes() == [SourceMode.MOCK, SourceMode.REPLAY]


@pytest.mark.parametrize(
    ("kind", "mode"),
    [
        ("serial", SourceMode.PHYSICAL),
        ("udp", SourceMode.PHYSICAL),
        ("simulated", SourceMode.SIMULATION),
    ],
)
def test_a_configured_csi_source_is_offered_and_preferred(tmp_path, kind, mode) -> None:
    registry = default_registry(scenarios_dir=tmp_path, csi_settings=csi(csi_source=kind))
    assert registry.preferred is mode
    assert registry.modes() == [SourceMode.MOCK, SourceMode.REPLAY, mode]


def test_a_preferred_mode_that_is_not_registered_falls_back_to_mock() -> None:
    registry = ProviderRegistry(
        {SourceMode.MOCK: lambda clock: None}, preferred=SourceMode.PHYSICAL
    )  # type: ignore[arg-type,return-value]
    assert registry.preferred is SourceMode.MOCK


@pytest.mark.asyncio
async def test_the_server_starts_with_the_configured_source(make_coordinator, tmp_path) -> None:
    # --simulated: the synthetic CSI source (no hardware needed to open it)
    registry = default_registry(scenarios_dir=tmp_path, csi_settings=csi(csi_source="simulated"))
    coordinator = make_coordinator(providers=registry)
    await coordinator.startup()
    try:
        source = coordinator.source_status()
        assert (source.mode, source.state) == (SourceMode.SIMULATION, SourceStatus.READY)
        assert coordinator.config().source_mode is SourceMode.SIMULATION
    finally:
        await coordinator.shutdown()


@pytest.mark.asyncio
async def test_a_source_that_cannot_be_opened_does_not_stop_the_server(
    make_coordinator, tmp_path
) -> None:
    # --serial without a port: the receiver cannot be opened (CSI_NOT_CONFIGURED)
    registry = default_registry(scenarios_dir=tmp_path, csi_settings=csi(csi_source="serial"))
    coordinator = make_coordinator(providers=registry)
    await coordinator.startup()
    try:
        source = coordinator.source_status()
        assert (source.mode, source.state) == (SourceMode.MOCK, SourceStatus.READY)
        assert source.message is not None
        assert "physical source could not be opened" in source.message
        assert "mock" in source.message
    finally:
        await coordinator.shutdown()


def test_the_panel_can_ask_which_sources_there_are(make_coordinator, tmp_path) -> None:
    registry = default_registry(scenarios_dir=tmp_path, csi_settings=csi(csi_source="simulated"))
    app = create_app(make_coordinator(providers=registry), with_device=False)
    with TestClient(app) as client:
        assert client.get("/api/source/modes").json() == ["mock", "replay", "simulation"]
        assert client.get("/api/source").json()["mode"] == "simulation"
