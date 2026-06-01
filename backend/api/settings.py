from fastapi import APIRouter, Request

from config import AppConfig, save_config

router = APIRouter()


@router.get("/settings")
async def get_settings(request: Request):
    return request.app.state.config


@router.put("/settings")
async def update_settings(request: Request):
    body = await request.json()
    config = request.app.state.config
    for key, value in body.items():
        if hasattr(config, key):
            setattr(config, key, value)
    save_config(config)

    engine = request.app.state.engine
    if engine and engine.session:
        import libtorrent as lt
        sp = lt.settings_pack()
        if "download_rate_limit" in body:
            sp.set_int(lt.settings_pack.download_rate_limit, config.download_rate_limit)
        if "upload_rate_limit" in body:
            sp.set_int(lt.settings_pack.upload_rate_limit, config.upload_rate_limit)
        if "listen_port" in body:
            sp.set_str(lt.settings_pack.listen_interfaces, f"0.0.0.0:{config.listen_port}")
        engine.session.apply_settings(sp)

    return config
