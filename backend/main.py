from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import load_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    Path(config.download_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="BT Downloader", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/stats")
async def get_stats():
    return {"active_tasks": 0, "total_tasks": 0, "download_rate": 0, "upload_rate": 0}
