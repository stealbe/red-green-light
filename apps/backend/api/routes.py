import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from rlgl_core.contracts.api import GameSnapshot, SourceSelection, StartGameRequest
from rlgl_core.contracts.base import ContractModel
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.game import PlayerState
from rlgl_core.contracts.hardware import DeviceStatus
from rlgl_core.contracts.sources import SourceStatusPayload

from adapters.virtual import VirtualController
from config import settings
from providers.base import DatasetInfo
from services.coordinator import Coordinator
from services.device_supervisor import DeviceSupervisor
from services.errors import AppError

router = APIRouter(prefix="/api")

# Liveness probe outside /api, for launch scripts and tools that poll a conventional path.
health_router = APIRouter()


@health_router.get("/health")
async def health() -> dict[str, str]:
    """The process is up and serving. No dependencies are checked (use /api/status for state)."""
    return {"status": "ok"}


def get_coordinator(request: Request) -> Coordinator:
    return request.app.state.coordinator


Coord = Annotated[Coordinator, Depends(get_coordinator)]


@router.get("/status")
async def status(coordinator: Coord) -> dict[str, Any]:
    source = coordinator.source_status()
    snapshot = coordinator.snapshot()
    return {
        "name": settings.app_name,
        "status": "online",
        "version": settings.app_version,
        "environment": settings.app_env,
        "phase": snapshot.phase,
        "source": source.model_dump(mode="json", by_alias=True),
    }


@router.get("/game")
async def get_game(coordinator: Coord) -> GameSnapshot:
    return coordinator.snapshot()


@router.post("/game/start")
async def start_game(coordinator: Coord, body: StartGameRequest | None = None) -> GameSnapshot:
    roster = [p.id for p in body.players] if body is not None and body.players else None
    return await coordinator.start_game(roster)


@router.post("/game/stop")
async def stop_game(coordinator: Coord) -> GameSnapshot:
    return await coordinator.stop_game()


@router.post("/game/reset")
async def reset_game(coordinator: Coord) -> GameSnapshot:
    return await coordinator.reset_game()


@router.post("/game/finish")
async def finish_game(coordinator: Coord) -> GameSnapshot:
    return await coordinator.finish_game()


@router.get("/config")
async def get_config(coordinator: Coord) -> GameConfig:
    return coordinator.config()


@router.post("/config")
async def set_config(config: GameConfig, coordinator: Coord) -> GameConfig:
    return await coordinator.set_config(config)


@router.get("/source")
async def get_source(coordinator: Coord) -> SourceStatusPayload:
    return coordinator.source_status()


@router.post("/source")
async def select_source(selection: SourceSelection, coordinator: Coord) -> SourceStatusPayload:
    return await coordinator.select_source(selection)


@router.get("/source/modes")
async def get_source_modes(coordinator: Coord) -> list[str]:
    """The source modes this server can open (mock and replay always; a CSI source if configured)."""
    return [mode.value for mode in coordinator.providers.modes()]


@router.get("/source/datasets")
async def get_datasets(coordinator: Coord) -> list[DatasetInfo]:
    """Server-side allowlisted replay datasets (IDs only, never filesystem paths)."""
    return await asyncio.to_thread(coordinator.providers.datasets)


@router.post("/source/calibrate", status_code=202)
async def calibrate_source(coordinator: Coord) -> SourceStatusPayload:
    return await coordinator.calibrate_source()


@router.get("/players")
async def get_players(coordinator: Coord) -> tuple[PlayerState, ...]:
    return coordinator.players()


def get_device(request: Request) -> DeviceSupervisor:
    device = request.app.state.device
    if device is None:
        raise AppError(404, "NO_DEVICE", "No hardware controller is configured.")
    return device


Device = Annotated[DeviceSupervisor, Depends(get_device)]


class LinkRequest(ContractModel):
    up: bool


@router.get("/device")
async def get_device_status(device: Device) -> DeviceStatus:
    return device.status


@router.post("/device/virtual/link")
async def set_virtual_link(body: LinkRequest, device: Device) -> DeviceStatus:
    """Engineering aid: simulate losing/restoring the link of the *virtual* controller."""
    if settings.app_env == "production" or not isinstance(device.controller, VirtualController):
        raise AppError(404, "NOT_AVAILABLE", "Only available for the virtual controller.")
    device.controller.set_link(body.up)
    if body.up:
        device.request_reconnect()  # do not wait for a retry delay that grew during the outage
    return device.status
