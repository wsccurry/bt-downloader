from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, field_validator
import libtorrent as lt

from config import AppConfig, save_config, detect_runtime

router = APIRouter()


class UpdateSettingsRequest(BaseModel):
    listen_port: int | None = None
    encryption_mode: str | None = None
    enable_utp: bool | None = None
    enable_dht: bool | None = None
    enable_lsd: bool | None = None
    disk_cache_mb: int | None = None
    max_connections_global: int | None = None
    active_downloads: int | None = None
    download_rate_limit: int | None = None
    upload_rate_limit: int | None = None
    download_dir: str | None = None
    auto_update_trackers: bool | None = None
    ssrf_mitigation: bool | None = None

    @field_validator("listen_port")
    @classmethod
    def validate_port(cls, v):
        if v is not None and not (1024 <= v <= 65535):
            raise ValueError("listen_port must be between 1024 and 65535")
        return v

    @field_validator("encryption_mode")
    @classmethod
    def validate_encryption(cls, v):
        if v is not None and v not in ("prefer", "force", "disabled"):
            raise ValueError("encryption_mode must be 'prefer', 'force', or 'disabled'")
        return v

    @field_validator("disk_cache_mb")
    @classmethod
    def validate_cache(cls, v):
        if v is not None and not (16 <= v <= 4096):
            raise ValueError("disk_cache_mb must be between 16 and 4096")
        return v

    @field_validator("download_rate_limit", "upload_rate_limit")
    @classmethod
    def validate_rate(cls, v):
        if v is not None and v < 0:
            raise ValueError("Rate limit must be >= 0")
        return v


@router.get("/settings")
async def get_settings(request: Request):
    return request.app.state.config


@router.get("/system-info")
async def get_system_info(request: Request):
    engine = request.app.state.engine
    return engine.get_runtime_info()


@router.put("/settings")
async def update_settings(request: Request):
    body = await request.json()
    try:
        update = UpdateSettingsRequest.model_validate(body)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    config: AppConfig = request.app.state.config
    in_docker = detect_runtime() == "docker"

    for field_name, value in update.model_dump(exclude_none=True).items():
        if in_docker and field_name == "ssrf_mitigation":
            continue
        setattr(config, field_name, value)
    save_config(config)

    engine = request.app.state.engine
    if engine and engine.session:
        new_settings = {}
        if update.download_rate_limit is not None:
            new_settings["download_rate_limit"] = config.download_rate_limit
        if update.upload_rate_limit is not None:
            new_settings["upload_rate_limit"] = config.upload_rate_limit
        if update.listen_port is not None:
            new_settings["listen_interfaces"] = f"0.0.0.0:{config.listen_port}"
        if update.ssrf_mitigation is not None and not in_docker:
            new_settings["ssrf_mitigation"] = config.ssrf_mitigation
        if update.encryption_mode is not None:
            enc_policy = {
                "prefer": int(lt.enc_policy.pe_enabled),
                "force": int(lt.enc_policy.pe_forced),
                "disabled": int(lt.enc_policy.pe_disabled),
            }
            new_settings["out_enc_policy"] = enc_policy[config.encryption_mode]
            new_settings["in_enc_policy"] = enc_policy[config.encryption_mode]
        if update.enable_utp is not None and not in_docker:
            new_settings["enable_outgoing_utp"] = config.enable_utp
            new_settings["enable_incoming_utp"] = config.enable_utp
        if update.enable_dht is not None and not in_docker:
            new_settings["enable_dht"] = config.enable_dht
        if update.enable_lsd is not None and not in_docker:
            new_settings["enable_lsd"] = config.enable_lsd
        if update.disk_cache_mb is not None:
            new_settings["cache_size"] = (config.disk_cache_mb * 1024 * 1024) // 16384
        if update.max_connections_global is not None:
            new_settings["connections_limit"] = config.max_connections_global
        if update.active_downloads is not None:
            new_settings["active_downloads"] = config.active_downloads
        if new_settings:
            engine.session.apply_settings(new_settings)

        # Handle tracker updater start/stop
        if update.auto_update_trackers is not None and hasattr(engine, "tracker_updater"):
            if config.auto_update_trackers and not engine.tracker_updater._running:
                engine.tracker_updater.start()
            elif not config.auto_update_trackers and engine.tracker_updater._running:
                engine.tracker_updater.stop()

    return config
