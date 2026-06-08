import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import load_config
from engine import TorrentEngine
from models import GlobalStats
from api.tasks import router as tasks_router
from api.settings import router as settings_router
from api.stream import router as stream_router
from api.ws import router as ws_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    Path(config.download_dir).mkdir(parents=True, exist_ok=True)

    engine = TorrentEngine.get_instance(config)
    engine.start()
    app.state.engine = engine
    app.state.config = config

    async def broadcast_status():
        while True:
            try:
                tasks_list = engine.get_all_status()
                data = {
                    "type": "task_update",
                    "tasks": [t.model_dump() for t in tasks_list],
                }
                from api.ws import manager
                await manager.broadcast(data)
            except Exception:
                logger.exception("Broadcast error")
            await asyncio.sleep(1)

    broadcast_task = asyncio.create_task(broadcast_status())

    yield

    broadcast_task.cancel()
    try:
        await broadcast_task
    except asyncio.CancelledError:
        pass
    engine.stop()


app = FastAPI(title="BT Downloader", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(stream_router, prefix="/api")
app.include_router(ws_router)


@app.get("/api/stats", response_model=GlobalStats)
async def get_stats():
    engine = app.state.engine
    if not engine:
        return GlobalStats()
    tasks_list = engine.get_all_status()
    return GlobalStats(
        download_rate=sum(t.download_rate for t in tasks_list),
        upload_rate=sum(t.upload_rate for t in tasks_list),
        active_tasks=sum(1 for t in tasks_list if t.state in ("downloading", "downloading_metadata")),
        total_tasks=len(tasks_list),
    )


_static_env = os.environ.get("BT_STATIC_DIR")
static_dir = _static_env if _static_env else os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
