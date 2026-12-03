"""Every shipped scenario must reproduce its declared result through the real coordinator."""

import ast
from pathlib import Path

import pytest
from rlgl_core.contracts.api import SourceSelection
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import GamePhase, SourceMode
from rlgl_core.contracts.sources import SessionContext
from rlgl_core.game.clock import ManualClock

from config import settings
from providers.registry import ProviderRegistry, default_registry
from providers.replay import ReplayProvider, ScenarioCatalog

SCENARIOS_DIR = settings.scenarios_dir
SHIPPED = sorted(p.name for p in SCENARIOS_DIR.iterdir() if (p / "scenario.json").is_file())
BACKEND = Path(__file__).resolve().parents[1]
CORE = BACKEND.parent.parent / "core" / "src" / "rlgl_core"


def test_scenarios_are_shipped():
    assert {"b-red-violation", "a-finish-win", "a-violation-then-finish"} <= set(SHIPPED)


def virtual_time_registry(clock: ManualClock) -> ProviderRegistry:
    """Default registry, but replay sleeps advance the manual clock instead of waiting."""
    catalog = ScenarioCatalog(SCENARIOS_DIR)

    async def sleep(seconds: float) -> None:
        clock.advance(max(1, round(seconds * 1000)))

    base = default_registry(scenarios_dir=SCENARIOS_DIR)
    return ProviderRegistry(
        {
            SourceMode.MOCK: lambda session_time: base.create(SourceMode.MOCK, session_time),
            SourceMode.REPLAY: lambda session_time: ReplayProvider(
                catalog, session_time_ms=session_time, sleep=sleep
            ),
        },
        catalogs=(catalog,),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("dataset_id", SHIPPED)
async def test_shipped_scenario_reproduces_its_expected_result(make_coordinator, clock, dataset_id):
    coordinator = make_coordinator(providers=virtual_time_registry(clock))
    await coordinator.startup()
    info = next(i for i in coordinator.providers.datasets() if i.dataset_id == dataset_id)
    expected = ScenarioCatalog(SCENARIOS_DIR).load(dataset_id).manifest.expected
    assert expected is not None, "shipped scenarios must declare their expected result"

    status = await coordinator.select_source(
        SourceSelection(mode=SourceMode.REPLAY, dataset_id=dataset_id)
    )
    assert "not CSI" in (status.message or "")
    config = GameConfig.model_validate(
        {
            **coordinator.config().model_dump(by_alias=True),
            "gameMode": info.game_mode.value,
            **info.recommended_config,
        }
    )
    await coordinator.set_config(config)
    await coordinator.start_game()

    generation = coordinator._generation
    context = SessionContext(session_id=coordinator.snapshot().session_id, generation=generation)
    async for observation in coordinator.provider.stream(context):
        await coordinator.ingest(observation, generation)
        if coordinator.snapshot().phase == GamePhase.FINISHED:
            break

    result = coordinator.snapshot().result
    assert result is not None
    assert (result.reason, result.winner_id) == (expected.reason, expected.winner_id)
    await coordinator.shutdown()


# ------------------------------------------------------------------------ isolation guard


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_coordinator_depends_only_on_the_provider_contract():
    imported = imported_modules(BACKEND / "services" / "coordinator.py")
    forbidden = {"providers.replay", "providers.mock"}
    assert imported.isdisjoint(forbidden)
    assert {m for m in imported if m.startswith("providers")} == {
        "providers.base",
        "providers.registry",
    }


def test_core_game_logic_knows_nothing_about_providers_or_replay():
    for path in CORE.rglob("*.py"):
        assert not any(
            m.startswith(("providers", "services", "replay")) for m in imported_modules(path)
        ), path


def test_replay_provider_does_not_import_coordinator_or_game_engine():
    imported = imported_modules(BACKEND / "providers" / "replay.py")
    assert not any(m.startswith(("services", "rlgl_core.game")) for m in imported)


@pytest.mark.asyncio
async def test_positions_are_advertised_only_by_recordings_that_contain_them():
    from rlgl_core.contracts.sources import SourceConfig

    async def capabilities(dataset_id: str):
        provider = ReplayProvider(ScenarioCatalog(SCENARIOS_DIR), session_time_ms=lambda: 0)
        await provider.open(
            SourceConfig(source_id="x", mode=SourceMode.REPLAY, dataset_id=dataset_id)
        )
        return provider.capabilities

    assert (await capabilities("a-walk-to-finish")).supports_position
    assert not (await capabilities("a-finish-win")).supports_position
    assert not (await capabilities("b-red-violation")).supports_position
