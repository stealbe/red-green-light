from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from adapters.jsonl_stream import JsonLinesController, tcp_connection
from adapters.virtual import VirtualController
from api.errors import register_error_handlers
from api.routes import health_router
from api.routes import router as api_router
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


def create_app(
    coordinator: Coordinator | None = None,
    *,
    device: DeviceSupervisor | None = None,
    with_device: bool = True,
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
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    app.include_router(ws_router)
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
