import pytest
from fastapi.testclient import TestClient

from main import create_app


def _client(coordinator):
    with TestClient(create_app(coordinator, with_device=False)) as client:
        client.coordinator = coordinator
        yield client


@pytest.fixture
def api(make_coordinator):
    """Heartbeats every 50 ms: for the tests that are about the heartbeat."""
    yield from _client(make_coordinator(heartbeat_interval_s=0.05))


@pytest.fixture
def quiet_api(make_coordinator):
    """No heartbeat during a test. A heartbeat may arrive at any moment by contract, so a test that
    checks the order of the *game* events must not share the wire with one (on a slow runner 50 ms
    pass between two reads)."""
    yield from _client(make_coordinator(heartbeat_interval_s=300))


def test_snapshot_first_then_ordered_events(quiet_api):
    api = quiet_api
    with api.websocket_connect("/ws/events") as ws:
        snapshot = ws.receive_json()
        assert snapshot["type"] == "system.snapshot"
        assert snapshot["schemaVersion"] == 1
        assert snapshot["sequence"] == snapshot["data"]["game"]["lastEventSequence"]
        assert snapshot["data"]["game"]["phase"] == "idle"
        assert snapshot["data"]["source"]["state"] == "ready"

        assert api.post("/api/game/start").status_code == 200
        started = ws.receive_json()
        state = ws.receive_json()
        assert [started["type"], state["type"]] == ["game.started", "game.state"]
        assert started["sequence"] == snapshot["sequence"] + 1
        assert state["sequence"] == started["sequence"] + 1
        assert state["sequence"] == state["data"]["lastEventSequence"]
        assert state["data"]["phase"] == "countdown"
        assert started["sessionId"] == state["sessionId"] == state["data"]["sessionId"]

        api.post("/api/game/stop")
        finished = ws.receive_json()
        assert (finished["type"], finished["data"]["reason"]) == ("game.finished", "stopped")


def test_idle_connection_receives_heartbeats_without_advancing_the_sequence(api):
    with api.websocket_connect("/ws/events") as ws:
        snapshot = ws.receive_json()
        heartbeat = ws.receive_json()
        assert heartbeat["type"] == "system.heartbeat"
        assert heartbeat["sequence"] == heartbeat["data"]["latestSequence"] == snapshot["sequence"]
        assert heartbeat["data"]["health"] == "ok"
    assert api.coordinator.bus.last_sequence == snapshot["sequence"]


def test_reconnect_gets_a_fresh_snapshot_and_unsubscribes_the_old_client(api):
    with api.websocket_connect("/ws/events") as ws:
        ws.receive_json()
        api.post("/api/game/start")
    with api.websocket_connect("/ws/events") as ws:
        snapshot = ws.receive_json()
        assert snapshot["data"]["game"]["phase"] == "countdown"
        assert snapshot["sequence"] == api.coordinator.bus.last_sequence
    api.post("/api/game/stop")  # publishing after clients left must not fail
    assert api.coordinator.bus.subscriber_count == 0
