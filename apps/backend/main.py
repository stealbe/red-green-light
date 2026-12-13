from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from adapters.jsonl_stream import JsonLinesController, tcp_connection
from adapters.virtual import VirtualController
from api.errors import register_error_handlers
from api.routes import health_router
from api.routes import router as api_router
from api.trusted_host import TrustedHostMiddleware
from config import settings
from services.coordinator import Coordinator
from services.device_supervisor import DeviceSupervisor
from ws.events import router as ws_router


def build_device(coordinator: Coordinator) -> DeviceSupervisor:
    """Wire the configured hardware controller to the supervisor (both directions)."""

    def report(status):  # device-initiated changes (link loss, command expiry)
        supervisor.report(status)

    if settings.device_kind == "tcp":
        controller = JsonLinesController(
            tcp_connection(settings.device_tcp_host, settings.device_tcp_port), on_change=report
        )
    else:
        controller = VirtualController(ttl_s=settings.device_ttl_s, on_change=report)
    supervisor = DeviceSupervisor(coordinator, controller)
    return supervisor


def trusted_hosts() -> list[str]:
    """Names besides localhost and IP addresses; the test client calls itself "testserver"."""
    extra = ["testserver"] if settings.app_env == "testing" else []
    return [*settings.allowed_hosts, *extra]


def web_app_available(web_dir: Path) -> bool:
    return (web_dir / "index.html").is_file()


def create_app(
    coordinator: Coordinator | None = None,
    *,
    device: DeviceSupervisor | None = None,
    with_device: bool = True,
    web_dir: Path | None = None,
) -> FastAPI:
    coordinator = coordinator if coordinator is not None else Coordinator()
    if device is None and with_device:
        device = build_device(coordinator)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await coordinator.startup()
        if device is not None:
            await device.start()
        try:
            yield
        finally:
            if device is not None:
                await device.stop()
            await coordinator.shutdown()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.app_debug,
        description="Game control, CSI integration and simulation API",
        lifespan=lifespan,
    )
    app.state.coordinator = coordinator
    app.state.device = device

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last, so it runs first: a request for a foreign host name goes no further.
    app.add_middleware(TrustedHostMiddleware, allowed=trusted_hosts())
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    app.include_router(ws_router)
    # Last on purpose: the API, the WebSocket, /health and /docs are matched before this catch-all.
    web = web_dir if web_dir is not None else settings.web_dir
    if web_app_available(web):
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
        log_level=settings.log_level.lower(),
    )
