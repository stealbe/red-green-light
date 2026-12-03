import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from rlgl_core.contracts.api import GameSnapshot, SourceSelection, StartGameRequest
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.game import PlayerState
from rlgl_core.contracts.sources import SourceStatusPayload

from config import settings
from providers.base import DatasetInfo
from services.coordinator import Coordinator

router = APIRouter(prefix="/api")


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
