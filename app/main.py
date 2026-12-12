"""
main.py — the web app (FastAPI). This is what the server runs.

Start it:
    .venv/bin/uvicorn app.main:app --reload --port 8000
Then open:
    http://127.0.0.1:8000/docs      every route, and you can try them in the browser

It puts together:
    the routes          app/routes/orders.py           (/api/...)
                        app/routes/campaigns.py        (/api/campaigns/..., card #33)
    the files           storage/ served at /files/...  (photos, previews, results)
    CORS                lets the React app (another address) call this API
    the tables          made at start-up if they are missing
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import create_tables
from app.routes import campaigns, orders


@asynccontextmanager
async def lifespan(app):
    """Runs once when the server starts (before `yield`), and once when it stops (after)."""
    create_tables()                         # make any missing tables
    yield


def create_app():
    """Build the web app. A function, so tests can make a fresh app with their own settings."""
    app = FastAPI(title="Ekattor Studio API", lifespan=lifespan)

    # CORS: the React app runs on another address (http://localhost:5173). Browsers block
    # calls between addresses unless the API says "this address is allowed".
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.FRONTEND_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # The routes: /api/orders/..., /api/prices, /api/health, /api/campaigns/...
    app.include_router(orders.router)
    app.include_router(campaigns.router)        # /api/campaigns/... (card #33)

    # The files: storage/orders/a1b2c3d4/photo_1.png  →  /files/orders/a1b2c3d4/photo_1.png
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/files", StaticFiles(directory=settings.STORAGE_DIR), name="files")

    return app


# The app uvicorn runs:  uvicorn app.main:app
app = create_app()
