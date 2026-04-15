"""AI TV Studio — FastAPI application entry point."""
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import create_db_and_tables
from app.routers import episodes, jobs, scenes, seasons, shows

logging.basicConfig(level=settings.log_level.upper())

app = FastAPI(
    title="AI TV Studio",
    version="0.1.0",
    description="Automate TV show creation: story generation → video prompts → clips → episodes",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(shows.router)
app.include_router(seasons.router)
app.include_router(episodes.router)
app.include_router(scenes.router)
app.include_router(jobs.router)

# Serve generated media files
media_path = Path(settings.media_dir)
try:
    media_path.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=str(media_path)), name="media")
except (PermissionError, OSError):
    # Outside Docker the /app path may not be writable; tests set MEDIA_DIR
    # to a temp dir via conftest.py so this branch should not normally trigger.
    pass


@app.on_event("startup")
def on_startup() -> None:
    create_db_and_tables()


@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-tv-studio-backend"}
