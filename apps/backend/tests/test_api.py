import pytest
from fastapi.testclient import TestClient

from main import create_app

GREEN_1 = 1000


@pytest.fixture
def api(make_coordinator, clock):
    coordinator = make_coordinator()
    with TestClient(create_app(coordinator, with_device=False)) as client:
        client.coordinator = coordinator
        client.clock = clock
        yield client


def tick_to(api, session_ms: int) -> None:
    api.clock.advance(session_ms - api.coordinator.engine.session_time_ms())
    api.portal.call(api.coordinator.tick)


def error_of(response):
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    return body["error"]


def test_status_keeps_legacy_fields_and_adds_source(api):
    data = api.get("/api/status").json()
    assert data["status"] == "online"
    assert {"name", "version", "environment"} <= set(data)
    assert data["phase"] == "idle"
    assert data["source"]["state"] == "ready"
    assert data["source"]["mode"] == "mock"
    assert data["source"]["capabilities"]["zoneMotion"] is True


def test_health_probe_is_plain_liveness_outside_the_api_prefix(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert api.get("/api/health").status_code == 404  # lives at the conventional root path only


def test_idle_snapshot(api):
    data = api.get("/api/game").json()
    assert data["phase"] == "idle"
    assert data["sessionId"] is None and data["result"] is None and data["players"] == []
    assert data["gameMode"] == "B" and data["sourceMode"] == "mock"


def test_start_then_repeated_start_is_409(api):
    started = api.post("/api/game/start")
    assert started.status_code == 200
    assert started.json()["phase"] == "countdown"
    assert started.json()["sessionId"]
    repeated = api.post("/api/game/start")
    assert repeated.status_code == 409
    assert error_of(repeated)["code"] == "INVALID_PHASE"


def test_start_with_roster(api):
    response = api.post("/api/game/start", json={"players": [{"id": "alice"}]})
    assert response.status_code == 200
    assert [p["id"] for p in api.get("/api/players").json()] == ["alice"]


def test_duplicate_roster_ids_are_rejected_with_422(api):
    response = api.post("/api/game/start", json={"players": [{"id": "a"}, {"id": "a"}]})
    assert response.status_code == 422
    assert error_of(response)["code"] == "VALIDATION_ERROR"


def test_host_finish_only_in_green(api):
    api.post("/api/game/start")
    assert api.post("/api/game/finish").status_code == 409
    tick_to(api, GREEN_1 + 100)
    finished = api.post("/api/game/finish")
    assert finished.status_code == 200
    assert finished.json()["result"]["reason"] == "winner"


def test_stop_and_reset_are_idempotent(api):
    assert api.post("/api/game/stop").status_code == 200  # IDLE
    api.post("/api/game/start")
    assert api.post("/api/game/stop").json()["result"]["reason"] == "stopped"
    assert api.post("/api/game/stop").status_code == 200
    assert api.post("/api/game/reset").json()["phase"] == "idle"
    assert api.post("/api/game/reset").status_code == 200


def test_config_roundtrip_and_validation(api):
    config = api.get("/api/config").json()
    assert config["countdownMs"] == 1000 and "finishZoneId" in config
    config["countdownMs"] = 10
    assert api.post("/api/config", json=config).status_code == 200
    assert api.get("/api/config").json()["countdownMs"] == 10

    invalid = {**config, "greenMinMs": 9000, "greenMaxMs": 1000}
    assert error_of(api.post("/api/config", json=invalid))["code"] == "VALIDATION_ERROR"
    assert api.post("/api/config", json={**config, "bogus": 1}).status_code == 422

    mismatch = api.post("/api/config", json={**config, "sourceMode": "replay"})
    assert mismatch.status_code == 400
    assert error_of(mismatch)["code"] == "SOURCE_MODE_MISMATCH"

    api.post("/api/game/start")
    assert api.post("/api/config", json=config).status_code == 409


def test_source_endpoints(api):
    unsupported = api.post("/api/source", json={"mode": "physical"})
    assert unsupported.status_code == 409
    assert error_of(unsupported)["code"] == "UNSUPPORTED_SOURCE"
    unknown = api.post("/api/source", json={"mode": "mock", "scenarioId": "nope"})
    assert unknown.status_code == 404
    ok = api.post("/api/source", json={"mode": "mock", "scenarioId": "move"})
    assert ok.status_code == 200 and "move" in ok.json()["message"]
    assert api.get("/api/source").json()["state"] == "ready"
    calibrated = api.post("/api/source/calibrate")
    assert calibrated.status_code == 202 and calibrated.json()["state"] == "ready"


def test_mode_a_through_the_api(api):
    config = api.get("/api/config").json()
    config.update(gameMode="A", playerCount=2)
    assert api.post("/api/config", json=config).status_code == 200
    solo = api.post("/api/game/start", json={"players": [{"id": "solo"}]})
    assert solo.status_code == 400 and error_of(solo)["code"] == "INVALID_ROSTER"
    assert api.post("/api/game/start").status_code == 200
    assert [p["trackId"] for p in api.get("/api/players").json()] == ["track-1", "track-2"]
    assert api.post("/api/game/finish").status_code == 409  # no host override in A


def test_unknown_route_uses_the_error_envelope(api):
    response = api.get("/api/nope")
    assert response.status_code == 404
    assert error_of(response)["code"] == "HTTP_404"


def test_openapi_lists_the_documented_routes(api):
    paths = api.get("/openapi.json").json()["paths"]
    for path in (
        "/api/status",
        "/api/game",
        "/api/game/start",
        "/api/game/stop",
        "/api/game/reset",
        "/api/game/finish",
        "/api/config",
        "/api/source",
        "/api/source/calibrate",
        "/api/players",
    ):
        assert path in paths


def test_datasets_endpoint_lists_ids_and_recommended_config_only(api):
    datasets = api.get("/api/source/datasets").json()
    by_id = {d["datasetId"]: d for d in datasets}
    assert {"b-red-violation", "a-finish-win", "a-violation-then-finish"} <= set(by_id)
    sample = by_id["a-finish-win"]
    assert sample["gameMode"] == "A" and sample["kind"] == "scripted"
    assert sample["recommendedConfig"]["playerCount"] == 2
    assert not any("path" in key.lower() or "file" in key.lower() for key in sample)


def test_replay_selection_and_failures_keep_the_previous_source(api):
    for body, status, code in [
        ({"mode": "replay"}, 400, "DATASET_REQUIRED"),
        ({"mode": "replay", "datasetId": "nope"}, 404, "UNKNOWN_DATASET"),
        ({"mode": "replay", "datasetId": "../b-red-violation"}, 404, "UNKNOWN_DATASET"),
    ]:
        response = api.post("/api/source", json=body)
        assert (response.status_code, error_of(response)["code"]) == (status, code)
    assert api.get("/api/source").json()["mode"] == "mock"  # unchanged by the failed attempts

    ok = api.post("/api/source", json={"mode": "replay", "datasetId": "b-red-violation"})
    assert ok.status_code == 200
    source = ok.json()
    assert (source["mode"], source["state"], source["sourceId"]) == ("replay", "ready", "replay-1")
    assert "not CSI" in source["message"]
    assert source["capabilities"]["zoneMotion"] is True
    assert source["capabilities"]["personMotion"] is False
    assert source["capabilities"]["rawCsi"] is False
    assert api.get("/api/config").json()["sourceMode"] == "replay"
    assert api.get("/api/game").json()["sourceMode"] == "replay"


def test_replay_source_is_labelled_for_mode_b_and_a(api):
    api.post("/api/source", json={"mode": "replay", "datasetId": "b-red-violation"})
    config = api.get("/api/config").json()
    config.update(gameMode="A", playerCount=2)
    api.post("/api/config", json=config)
    # a zone-only recording cannot serve mode A: no emulation, a clear 409
    response = api.post("/api/game/start")
    assert response.status_code == 409
    assert error_of(response)["code"] == "UNSUPPORTED_CAPABILITY"
