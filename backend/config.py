import json
from pathlib import Path
from pydantic import BaseModel


class AppConfig(BaseModel):
    listen_port: int = 6881
    download_dir: str = str(Path.home() / "Downloads" / "bt-downloader")
    encryption_mode: str = "prefer"  # "prefer" | "force" | "disabled"
    enable_utp: bool = True
    enable_dht: bool = True
    enable_lsd: bool = True
    enable_pex: bool = True
    max_connections_global: int = 800
    max_connections_per_torrent: int = 200
    active_downloads: int = 10
    disk_cache_mb: int = 256
    download_rate_limit: int = 0  # 0 = unlimited
    upload_rate_limit: int = 0
    auto_update_trackers: bool = True
    tracker_list_url: str = "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_all.txt"


CONFIG_PATH = Path.home() / ".bt-downloader" / "config.json"


def load_config() -> AppConfig:
    if CONFIG_PATH.exists():
        return AppConfig.model_validate_json(CONFIG_PATH.read_text())
    return AppConfig()


def save_config(config: AppConfig) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(config.model_dump_json(indent=2))
