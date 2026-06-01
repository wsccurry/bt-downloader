from pydantic import BaseModel
from enum import IntEnum


class TorrentState(str):
    QUEUED_FOR_CHECKING = "queued_for_checking"
    CHECKING_FILES = "checking_files"
    DOWNLOADING_METADATA = "downloading_metadata"
    DOWNLOADING = "downloading"
    FINISHED = "finished"
    SEEDING = "seeding"
    ALLOCATING = "allocating"
    CHECKING_RESUME_DATA = "checking_resume_data"
    PAUSED = "paused"
    UNKNOWN = "unknown"


STATE_MAP = {
    0: TorrentState.QUEUED_FOR_CHECKING,
    1: TorrentState.CHECKING_FILES,
    2: TorrentState.DOWNLOADING_METADATA,
    3: TorrentState.DOWNLOADING,
    4: TorrentState.FINISHED,
    5: TorrentState.SEEDING,
    6: TorrentState.ALLOCATING,
    7: TorrentState.CHECKING_RESUME_DATA,
}


class TaskStatus(BaseModel):
    id: str
    name: str
    state: str = TorrentState.UNKNOWN
    progress: float = 0.0
    download_rate: int = 0
    upload_rate: int = 0
    seeds: int = 0
    peers: int = 0
    total_size: int = 0
    downloaded: int = 0
    save_path: str = ""


class FileInfo(BaseModel):
    index: int
    name: str
    size: int
    progress: float = 0.0
    priority: int = 4  # 0=ignore, 1=low, 4=normal, 7=top


class PeerInfo(BaseModel):
    ip: str
    client: str
    progress: float
    download_rate: int
    upload_rate: int
    flags: str = ""


class GlobalStats(BaseModel):
    download_rate: int = 0
    upload_rate: int = 0
    active_tasks: int = 0
    total_tasks: int = 0
