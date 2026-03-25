"""Signals Dashboard API — FastAPI app serving data from SQLite."""
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

import aiosqlite
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes.signals import router as signals_router
from api.routes.trades import router as trades_router
from api.routes.stats import router as stats_router
from api.routes.live import router as live_router
from api.routes.auth import router as auth_router

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_raw_db = os.environ.get("DB_PATH", "signals.db")
DB_PATH = str(_PROJECT_ROOT / _raw_db) if not os.path.isabs(_raw_db) else _raw_db
CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await aiosqlite.connect(DB_PATH)
    app.state.db.row_factory = aiosqlite.Row
    yield
    await app.state.db.close()


app = FastAPI(title="Signals Dashboard API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(signals_router)
app.include_router(trades_router)
app.include_router(stats_router)
app.include_router(live_router)
app.include_router(auth_router)


@app.get("/health")
async def health():
    return {"status": "ok", "db": DB_PATH}


frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
