"""Serve the simulation API and the local dashboard."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .routes.simulations import router

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(title="Car Tuning Simulator API", version="0.1.0")
app.include_router(router)
app.mount("/assets", StaticFiles(directory=FRONTEND / "src"), name="assets")


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(FRONTEND / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
