"""The backend serves the built web app when there is one (the downloadable host package)."""

import pytest
from fastapi.testclient import TestClient

from main import create_app, web_app_available


@pytest.fixture
def web(tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html><title>panel</title>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('panel')", encoding="utf-8")
    return tmp_path


@pytest.fixture
def served(make_coordinator, web):
    with TestClient(create_app(make_coordinator(), with_device=False, web_dir=web)) as client:
        yield client


def test_the_web_app_is_served_at_the_root(served):
    page = served.get("/")
    assert page.status_code == 200 and "<title>panel</title>" in page.text
    assert page.headers["content-type"].startswith("text/html")
    asset = served.get("/assets/app.js")
    assert asset.status_code == 200 and "console.log" in asset.text


def test_the_api_the_websocket_health_and_docs_still_win_over_the_web_app(served):
    assert served.get("/api/status").json()["status"] == "online"
    assert served.get("/health").status_code == 200
    assert served.get("/docs").status_code == 200
    assert served.get("/openapi.json").status_code == 200
    with served.websocket_connect("/ws/events") as ws:
        assert ws.receive_json()["type"] == "system.snapshot"
    assert served.post("/api/game/start").status_code == 200  # a POST is not swallowed either


def test_unknown_paths_keep_the_json_error_envelope(served):
    for path in ("/api/nope", "/missing.txt"):
        response = served.get(path)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "HTTP_404"


def test_a_path_cannot_climb_out_of_the_web_folder(served, web):
    (web.parent / "secret.txt").write_text("nope", encoding="utf-8")
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        assert "nope" not in served.get(path).text


def test_without_a_web_app_only_the_api_is_served(make_coordinator, tmp_path):
    assert not web_app_available(tmp_path)  # an empty folder: no index.html
    with TestClient(create_app(make_coordinator(), with_device=False, web_dir=tmp_path)) as client:
        assert client.get("/").status_code == 404
        assert client.get("/api/status").status_code == 200
