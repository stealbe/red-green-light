import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

SLOW_CLIENT_CLOSE_CODE = 1013  # try again later: the client must reconnect and resync


@router.websocket("/ws/events")
async def events(websocket: WebSocket) -> None:
    """Server-to-client stream: snapshot first, then strictly later events (websocket.md)."""
    coordinator = websocket.app.state.coordinator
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
