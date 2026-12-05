import json
from pathlib import Path

import pytest
from rlgl_core.contracts.enums import MotionState, ObservationScope, SourceMode
from rlgl_core.contracts.sources import SessionContext, SourceConfig

from providers.base import SourceError
from providers.replay import ReplayProvider, ScenarioCatalog

CONTEXT = SessionContext(session_id="s-1", generation=2)


def manifest(scenario_id: str = "demo", **overrides) -> dict:
    data = {
        "schemaVersion": 1,
        "scenarioId": scenario_id,
        "description": "demo",
        "gameMode": "B",
        "durationMs": 2000,
        "provenance": {"kind": "scripted"},
    }
    data.update(overrides)
    return data


def record(t: int, motion: str = "still", **extra) -> dict:
    return {"tMs": t, "scope": "zone", "motion": motion, "quality": "valid", **extra}


def make_scenario(root: Path, scenario_id: str = "demo", rows=None, **manifest_overrides) -> Path:
    folder = root / scenario_id
    folder.mkdir(parents=True)
    (folder / "scenario.json").write_text(
        json.dumps(manifest(scenario_id, **manifest_overrides)), encoding="utf-8"
    )
    rows = rows if rows is not None else [record(0), record(500, "move"), record(1000)]
    (folder / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    return folder


class FakeTime:
    """Session clock + sleep that advances it; no real waiting."""

    def __init__(self) -> None:
        self.now = 0
        self.sleeps = 0

    def clock(self) -> int:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps += 1
        self.now += max(1, round(seconds * 1000))


def provider_for(root: Path, fake: FakeTime | None = None) -> ReplayProvider:
    fake = fake or FakeTime()
    return ReplayProvider(
        ScenarioCatalog(root), session_time_ms=fake.clock, sleep=fake.sleep, timestamp_ms=lambda: 7
    )


async def opened(root: Path, dataset_id: str = "demo", fake: FakeTime | None = None):
    provider = provider_for(root, fake)
    await provider.open(
        SourceConfig(source_id="replay-1", mode=SourceMode.REPLAY, dataset_id=dataset_id)
    )
    return provider


# ------------------------------------------------------------------------------ catalog


def test_catalog_lists_valid_scenarios_and_skips_broken_ones(tmp_path):
    make_scenario(tmp_path, "good", recommendedConfig={"countdownMs": 10})
    broken = make_scenario(tmp_path, "broken")
    (broken / "scenario.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "bad name").mkdir()
    (tmp_path / "stray.txt").write_text("x")
    infos = ScenarioCatalog(tmp_path).list()
    assert [i.dataset_id for i in infos] == ["good"]
    assert infos[0].recommended_config == {"countdownMs": 10}
    assert infos[0].kind == "scripted"


def test_catalog_on_a_missing_root_is_empty(tmp_path):
    assert ScenarioCatalog(tmp_path / "nowhere").list() == []


@pytest.mark.parametrize(
    "dataset_id",
    ["nope", "..", "../demo", "demo/..", "a/b", "a\\b", "C:\\x", "", ".hidden", "x" * 80],
)
def test_unknown_or_malicious_ids_are_just_unknown(tmp_path, dataset_id):
    make_scenario(tmp_path)
    with pytest.raises(SourceError) as error:
        ScenarioCatalog(tmp_path / "demo").load(dataset_id)
    assert (error.value.status, error.value.code) == (404, "UNKNOWN_DATASET")


def test_a_symlink_escaping_the_root_is_rejected(tmp_path):
    outside = make_scenario(tmp_path / "outside", "demo")
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "demo").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not permitted on this system")
    with pytest.raises(SourceError) as error:
        ScenarioCatalog(root).load("demo")
    assert error.value.code == "UNKNOWN_DATASET"


@pytest.mark.parametrize(
    ("what", "expected_fragment"),
    [
        ("bad-json-line", "observations.jsonl:2"),
        ("backwards", "goes backwards"),
        ("beyond-duration", "exceeds durationMs"),
        ("undeclared-track", "undeclared track"),
        ("scope-mismatch", "trackId"),
        ("unknown-field", "observations.jsonl:1"),
    ],
)
def test_invalid_records_are_rejected_with_the_line(tmp_path, what, expected_fragment):
    rows = {
        "bad-json-line": [record(0), "{oops"],
        "backwards": [record(500), record(100)],
        "beyond-duration": [record(0), record(5000)],
        "undeclared-track": [{**record(0), "scope": "person", "trackId": "t-9"}],
        "scope-mismatch": [{**record(0), "scope": "person"}],
        "unknown-field": [{**record(0), "sessionId": "x"}],
    }[what]
    overrides = {"trackIds": ["t-1"]} if what == "undeclared-track" else {}
    folder = make_scenario(tmp_path, rows=[], **overrides)
    (folder / "observations.jsonl").write_text(
        "".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows),
        encoding="utf-8",
    )
    with pytest.raises(SourceError) as error:
        ScenarioCatalog(tmp_path).load("demo")
    assert (error.value.status, error.value.code) == (503, "INVALID_DATASET")
    assert expected_fragment in error.value.message


@pytest.mark.parametrize(
    "overrides",
    [
        {"observationFile": "../secret.jsonl"},
        {"observationFile": "sub/obs.jsonl"},
        {"observationFile": "observations.txt"},
        {"recommendedConfig": {"sourceMode": "mock"}},
        {"recommendedConfig": {"greenMinMs": 9000, "greenMaxMs": 1000}},
        {"gameMode": "A", "recommendedConfig": {"playerCount": 1}},
        {"scenarioId": "other"},
        {"schemaVersion": 2},
        {"unexpected": 1},
    ],
)
def test_invalid_manifests_are_rejected(tmp_path, overrides):
    make_scenario(tmp_path, **overrides)
    with pytest.raises(SourceError) as error:
        ScenarioCatalog(tmp_path).load("demo")
    assert error.value.code == "INVALID_DATASET"


def test_missing_observation_file_is_invalid(tmp_path):
    folder = make_scenario(tmp_path)
    (folder / "observations.jsonl").unlink()
    with pytest.raises(SourceError) as error:
        ScenarioCatalog(tmp_path).load("demo")
    assert error.value.code == "INVALID_DATASET"


# ----------------------------------------------------------------------------- playback


@pytest.mark.asyncio
async def test_playback_follows_recorded_times_on_the_session_clock(tmp_path):
    make_scenario(tmp_path)
    fake = FakeTime()
    provider = await opened(tmp_path, fake=fake)
    seen = []
    async for observation in provider.stream(CONTEXT):
        assert fake.now >= observation.session_time_ms  # never emitted early
        seen.append((fake.now, observation))
    assert [o.session_time_ms for _, o in seen] == [0, 500, 1000]
    assert [o.motion for _, o in seen] == [MotionState.STILL, MotionState.MOVE, MotionState.STILL]
    assert fake.now == 1000  # real-time (1x) pacing, no skipping ahead
    first = seen[0][1]
    assert (first.session_id, first.source_id, first.timestamp_ms) == ("s-1", "replay-1", 7)
    assert [o.sequence for _, o in seen] == [1, 2, 3]
    assert len({o.observation_id for _, o in seen}) == 3
    assert first.observation_id.startswith("replay-1-g2-")


@pytest.mark.asyncio
async def test_stream_ends_at_eof_and_can_be_replayed_from_the_start(tmp_path):
    make_scenario(tmp_path)
    fake = FakeTime()
    provider = await opened(tmp_path, fake=fake)
    first = [o async for o in provider.stream(CONTEXT)]
    fake.now = 0  # a new round restarts the session clock
    second = [o async for o in provider.stream(SessionContext(session_id="s-2", generation=3))]
    assert [o.session_time_ms for o in first] == [o.session_time_ms for o in second]
    assert {o.session_id for o in second} == {"s-2"}


@pytest.mark.asyncio
async def test_late_start_does_not_wait_for_observations_already_due(tmp_path):
    make_scenario(tmp_path)
    fake = FakeTime()
    provider = await opened(tmp_path, fake=fake)
    fake.now = 600
    stream = provider.stream(CONTEXT)
    assert (await anext(stream)).session_time_ms == 0
    assert (await anext(stream)).session_time_ms == 500
    assert fake.sleeps == 0
    await stream.aclose()


@pytest.mark.asyncio
async def test_capabilities_reflect_what_the_recording_contains(tmp_path):
    fake = FakeTime()
    assert not provider_for(tmp_path, fake).capabilities.supports_zone_motion  # before open
    make_scenario(tmp_path, "zone-only")
    zone = (await opened(tmp_path, "zone-only")).capabilities
    assert (zone.supports_zone_motion, zone.supports_person_motion, zone.supports_position) == (
        True,
        False,
        False,
    )
    assert not zone.supports_csi

    people = [
        {
            **record(0),
            "scope": ObservationScope.PERSON.value,
            "trackId": "t-1",
            "position": {"x": 1.0, "y": 2.0},
        }
    ]
    make_scenario(
        tmp_path, "people", rows=people, gameMode="A", recommendedConfig={"playerCount": 2}
    )
    caps = (await opened(tmp_path, "people")).capabilities
    assert (caps.supports_person_motion, caps.supports_tracking, caps.supports_position) == (
        True,
        True,
        True,
    )
    assert not caps.supports_zone_motion


@pytest.mark.asyncio
async def test_identity_mapping_is_the_declared_one(tmp_path):
    make_scenario(tmp_path, "tracks", trackIds=["t-a", "t-b"])
    provider = await opened(tmp_path, "tracks")
    assert provider.track_ids(2) == ["t-a", "t-b"]
    assert provider.track_ids(1) == ["t-a"]
    with pytest.raises(SourceError) as error:
        provider.track_ids(3)
    assert (error.value.status, error.value.code) == (409, "IDENTITY_UNVERIFIED")
    make_scenario(tmp_path, "undeclared")
    with pytest.raises(SourceError):
        (await opened(tmp_path, "undeclared")).track_ids(2)


@pytest.mark.asyncio
async def test_lifecycle_and_provenance_label(tmp_path):
    make_scenario(tmp_path)
    provider = provider_for(tmp_path)
    with pytest.raises(RuntimeError):
        await provider.calibrate()
    with pytest.raises(RuntimeError):
        await anext(provider.stream(CONTEXT))
    with pytest.raises(SourceError) as missing:
        await provider.open(SourceConfig(source_id="x", mode=SourceMode.REPLAY))
    assert (missing.value.status, missing.value.code) == (400, "DATASET_REQUIRED")
    with pytest.raises(ValueError):
        await provider.open(SourceConfig(source_id="x", mode=SourceMode.MOCK, dataset_id="demo"))
    await provider.open(
        SourceConfig(source_id="x", mode=SourceMode.REPLAY, scenario_id="demo")  # alias accepted
    )
    await provider.calibrate()
    assert "not CSI" in provider.describe() and "demo" in provider.describe()
    await provider.close()
    await provider.close()  # idempotent
