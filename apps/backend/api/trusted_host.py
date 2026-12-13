"""Answer only requests addressed to this machine by a trusted name (DNS-rebinding protection).

The panel has no password: it relies on being reachable only locally (or on a trusted LAN). A web
page from a foreign NAME that resolves to 127.0.0.1 (DNS rebinding) would otherwise be "same
origin" for the browser and could drive the REST API. Such a request carries that foreign name in
its Host header, so the Host is checked: loopback names, any IP address (an address cannot be
rebound) and the names in ``ALLOWED_HOSTS`` pass; everything else gets 400 (a WebSocket is closed).
"""

import ipaddress
from collections.abc import Iterable

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

LOOPBACK_NAMES = {"localhost"}


def host_name(host: str) -> str:
    """The name part of a Host header: without the port, IPv6 without brackets, lower case."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[1 : host.find("]")] if "]" in host else host[1:]
    if host.count(":") == 1:
        return host.split(":", 1)[0]
    return host


def host_allowed(host: str | None, allowed: Iterable[str]) -> bool:
    if not host:
        return False
    name = host_name(host)
    if name in LOOPBACK_NAMES or name in {h.lower() for h in allowed}:
        return True
    try:
        ipaddress.ip_address(name.split("%", 1)[0])  # an IPv6 zone id is not part of the address
    except ValueError:
        return False
    return True


class TrustedHostMiddleware:
    def __init__(self, app: ASGIApp, allowed: Iterable[str] = ()) -> None:
        self.app = app
        self.allowed = tuple(allowed)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        host = headers.get(b"host", b"").decode("latin-1")
        if host_allowed(host, self.allowed):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        response = PlainTextResponse("Invalid host header", status_code=400)
        await response(scope, receive, send)
