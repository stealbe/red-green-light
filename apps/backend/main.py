from fastapi import FastAPI

app = FastAPI(
    title="RED LIGHT / GREEN LIGHT",
    description="Game control, CSI integration and simulation API",
    version="0.1.0",
)


@app.get("/api/status")
async def status():
    return {
        "name": "RED LIGHT / GREEN LIGHT",
        "status": "online",
        "version": "0.1.0",
    }
