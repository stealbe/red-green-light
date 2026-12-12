"""Only pages from this machine (or the panel's own address) may read the event stream."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from main import create_app
from ws.events import origin_allowed

ALLOWED = ["http://localhost:5173"]


@pytest.mark.parametrize(
    ("origin", "host"),
    [
        (None, "127.0.0.1:8000"),  # not a browser: tools, scripts
        ("http://127.0.0.1:8000", "127.0.0.1:8000"),  # the packaged panel itself
        ("http://localhost:5193", "127.0.0.1:8019"),  # the dev server / e2e on another port
        ("http://[::1]:8000", "[::1]:8000"),
        ("http://192.168.1.20:8000", "192.168.1.20:8000"),  # the panel opened from the LAN
        ("http://localhost:5173", "example:1"),  # a configured origin
    ],
)
def test_pages_from_this_machine_or_the_panel_itself_are_allowed(origin, host):
    assert origin_allowed(origin, host, ALLOWED)


@pytest.mark.parametrize(
    ("origin", "host"),
    [
        ("https://evil.example", "127.0.0.1:8000"),
        ("http://192.168.1.99:8000", "192.168.1.20:8000"),  # another machine's page
        ("http://127.0.0.1.evil.example", "127.0.0.1:8000"),  # looks like loopback, is not
        ("null", "127.0.0.1:8000"),  # a sandboxed page or a local file
        # DNS rebinding: a foreign name that resolves to the panel sends a matching Host
        ("http://rebind.evil.example:8000", "rebind.evil.example:8000"),
    ],
)
def test_pages_from_other_sites_are_refused(origin, host):
    assert not origin_allowed(origin, host, ALLOWED)


def test_the_server_closes_a_foreign_page_and_serves_its_own(make_coordinator):
    with TestClient(create_app(make_coordinator(), with_device=False)) as client:
        with (
            pytest.raises(WebSocketDisconnect) as refused,
            client.websocket_connect("/ws/events", headers={"origin": "https://evil.example"}),
        ):
            pass
        assert refused.value.code == 1008
        with client.websocket_connect(
            "/ws/events", headers={"origin": "http://127.0.0.1:8000"}
        ) as ws:
            assert ws.receive_json()["type"] == "system.snapshot"
