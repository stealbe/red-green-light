import time

import pytest
from fastapi.testclient import TestClient

from config import settings
from main import create_app


def wait_until(predicate, timeout_s: float = 4.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    raise AssertionError("condition not met in time")


@pytest.fixture
def api(make_coordinator):
    with TestClient(create_app(make_coordinator())) as client:
        yield client


def device_state(api) -> dict:
    return api.get("/api/device").json()


def start_a(api) -> None:
    config = api.get("/api/config").json()
    config.update(gameMode="A", playerCount=2)
    assert api.post("/api/config", json=config).status_code == 200
    assert api.post("/api/game/start").status_code == 200


def test_device_connects_at_startup(api):
    state = wait_until(lambda: (s := device_state(api))["connected"] and s)
    assert state["display"] is None and state["errorCode"] is None


def test_device_follows_mode_a_and_ignores_mode_b(api):
    wait_until(lambda: device_state(api)["connected"])
    assert api.post("/api/game/start").status_code == 200  # B: controller unused
    time.sleep(0.2)
    assert device_state(api)["display"] is None
    api.post("/api/game/reset")

    start_a(api)
    display = wait_until(
        lambda: (d := device_state(api)["display"]) and d["phase"] == "countdown" and d
    )
    assert display["light"] == "off"


def test_simulated_link_loss_and_recovery(api):
    wait_until(lambda: device_state(api)["connected"])
    start_a(api)
    wait_until(lambda: (d := device_state(api)["display"]) and d["phase"] == "countdown")

    lost = api.post("/api/device/virtual/link", json={"up": False})
    assert lost.status_code == 200
    state = wait_until(lambda: not (s := device_state(api))["connected"] and s)
    assert state["errorCode"] in ("LINK_DOWN", "DEVICE_UNREACHABLE")
    assert api.get("/api/game").json()["phase"] == "countdown"  # the game is unaffected

    api.post("/api/device/virtual/link", json={"up": True})
    recovered = wait_until(
        lambda: (
            (s := device_state(api))["connected"]
            and s["display"]
            and s["display"]["phase"] == "countdown"
            and s
        )
    )
    assert recovered["errorCode"] is None


def test_link_endpoint_is_disabled_in_production(api, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    response = api.post("/api/device/virtual/link", json={"up": False})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_AVAILABLE"


def test_no_device_configured(make_coordinator):
    with TestClient(create_app(make_coordinator(), with_device=False)) as client:
        response = client.get("/api/device")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NO_DEVICE"


def test_device_updates_arrive_on_the_websocket_in_order(api):
    wait_until(lambda: device_state(api)["connected"])
    with api.websocket_connect("/ws/events") as ws:
        snapshot = ws.receive_json()
        start_a(api)
        seen: list[dict] = []

        def countdown_shown() -> bool:
            return any(
                e["type"] == "device.updated"
                and e["data"]["display"]
                and e["data"]["display"]["phase"] == "countdown"
                for e in seen
            )

        while not countdown_shown():
            event = ws.receive_json()
            if event["type"] != "system.heartbeat":
                seen.append(event)
        sequences = [e["sequence"] for e in seen]
        assert sequences == list(
            range(snapshot["sequence"] + 1, snapshot["sequence"] + 1 + len(seen))
        )
        update = next(
            e
            for e in seen
            if e["type"] == "device.updated"
            and e["data"]["display"]
            and e["data"]["display"]["phase"] == "countdown"
        )
        assert update["sessionId"] is None and update["sessionTimeMs"] is None
        assert update["data"]["connected"] is True
        assert update["data"]["display"]["phase"] == "countdown"
