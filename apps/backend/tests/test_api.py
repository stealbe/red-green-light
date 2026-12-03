import pytest
from fastapi.testclient import TestClient

from main import create_app

GREEN_1 = 1000


@pytest.fixture
def api(make_coordinator, clock):
    coordinator = make_coordinator()
    with TestClient(create_app(coordinator)) as client:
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
    unsupported = api.post("/api/source", json={"mode": "replay", "datasetId": "scenario-01"})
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
