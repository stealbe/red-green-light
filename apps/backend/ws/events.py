import asyncio
import ipaddress
from collections.abc import Iterable
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from config import settings

router = APIRouter()

SLOW_CLIENT_CLOSE_CODE = 1013  # try again later: the client must reconnect and resync
POLICY_CLOSE_CODE = 1008  # policy violation: a page from another site

LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def origin_allowed(origin: str | None, host: str | None, allowed: Iterable[str]) -> bool:
    """May a browser page from ``origin`` read the event stream?

    Browsers do not apply CORS to WebSockets: without this check any website open in the same
    browser could connect to the panel on 127.0.0.1 and read the game. Allowed: no Origin (not a
    browser: tools, tests), a page served from this machine (the panel itself, the dev server on
    another port), the same host the panel was opened at (from the LAN), the configured origins.
    """
    if not origin:
        return True
    if origin in allowed:
        return True
    parts = urlsplit(origin)
    if parts.hostname in LOOPBACK:
        return True
    # The panel opened from the LAN by its IP address. Only an IP literal: a page from a NAME that
    # merely resolves to this machine (DNS rebinding) also sends a matching Host header, so a name
    # proves nothing. Names must be listed in CORS_ORIGINS.
    if host is None or parts.netloc.lower() != host.lower() or parts.hostname is None:
        return False
    try:
        ipaddress.ip_address(parts.hostname)
    except ValueError:
        return False
    return True


@router.websocket("/ws/events")
async def events(websocket: WebSocket) -> None:
    """Server-to-client stream: snapshot first, then strictly later events (websocket.md)."""
    coordinator = websocket.app.state.coordinator
    if not origin_allowed(
        websocket.headers.get("origin"), websocket.headers.get("host"), settings.cors_origins
    ):
        await websocket.close(code=POLICY_CLOSE_CODE)
        return
    await websocket.accept()
    subscriber, snapshot = coordinator.open_subscription()
    try:
        await websocket.send_json(snapshot)
        while True:
            try:
                message = await asyncio.wait_for(
                    subscriber.queue.get(), coordinator.heartbeat_interval_s
                )
            except TimeoutError:
                await websocket.send_json(coordinator.heartbeat())
                continue
            if message is None:  # queue overflowed: drop the slow client, it resyncs on reconnect
                await websocket.close(code=SLOW_CLIENT_CLOSE_CODE)
                return
            await websocket.send_json(message)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        coordinator.bus.unsubscribe(subscriber)
