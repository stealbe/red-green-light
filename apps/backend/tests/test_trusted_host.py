"""The server answers only to this machine's addresses and trusted names (DNS rebinding)."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api.trusted_host import host_allowed, host_name
from main import create_app


@pytest.mark.parametrize(
    ("header", "name"),
    [
        ("localhost:8000", "localhost"),
        ("127.0.0.1", "127.0.0.1"),
        ("[::1]:8000", "::1"),
        ("Example.LAN:80", "example.lan"),
    ],
)
def test_the_name_is_taken_from_the_host_header(header, name):
    assert host_name(header) == name


@pytest.mark.parametrize(
    "host",
    [
        "localhost:8000",
        "127.0.0.1:8000",
        "[::1]:8000",
        "192.168.1.20:8000",
        "[fe80::1%25eth0]:8000",
        "panel.lan",
    ],
)
def test_this_machine_and_trusted_names_are_answered(host):
    assert host_allowed(host, ["panel.lan"])


@pytest.mark.parametrize("host", ["rebind.evil.example:8000", "localhost.evil.example", "", None])
def test_foreign_names_are_refused(host):
    assert not host_allowed(host, ["panel.lan"])


def test_the_server_refuses_a_rebound_name_for_http_and_websocket(make_coordinator):
    app = create_app(make_coordinator(), with_device=False)
    with TestClient(app) as client:
        assert client.get("/api/status").status_code == 200  # "testserver" in tests
        assert client.get("/api/status", headers={"host": "127.0.0.1:8000"}).status_code == 200
        foreign = {"host": "rebind.evil.example:8000"}
        assert client.get("/api/status", headers=foreign).status_code == 400
        assert client.post("/api/game/start", headers=foreign).status_code == 400
        with (
            pytest.raises(WebSocketDisconnect) as refused,
            client.websocket_connect("/ws/events", headers=foreign),
        ):
            pass
        assert refused.value.code == 1008
