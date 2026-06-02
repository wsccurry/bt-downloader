from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, field_validator

from config import AppConfig, save_config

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


@router.put("/settings")
async def update_settings(request: Request):
    body = await request.json()
    try:
        update = UpdateSettingsRequest.model_validate(body)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

    config: AppConfig = request.app.state.config
    for field_name, value in update.model_dump(exclude_none=True).items():
        setattr(config, field_name, value)
    save_config(config)

    engine = request.app.state.engine
    if engine and engine.session:
        import libtorrent as lt
        sp = lt.settings_pack()
        if update.download_rate_limit is not None:
            sp.set_int(lt.settings_pack.download_rate_limit, config.download_rate_limit)
        if update.upload_rate_limit is not None:
            sp.set_int(lt.settings_pack.upload_rate_limit, config.upload_rate_limit)
        if update.listen_port is not None:
            sp.set_str(lt.settings_pack.listen_interfaces, f"0.0.0.0:{config.listen_port}")
        engine.session.apply_settings(sp)

    return config
