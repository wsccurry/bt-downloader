import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request, UploadFile, File, Form, HTTPException

from models import TaskStatus, FileInfo

MAX_TORRENT_SIZE = 10 * 1024 * 1024  # 10 MB

router = APIRouter()


def get_engine(request: Request):
    return request.app.state.engine


@router.post("/tasks")
async def add_task(
    request: Request,
    source: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    engine = get_engine(request)

    if file:
        content = await file.read()
        if len(content) > MAX_TORRENT_SIZE:
            raise HTTPException(status_code=400, detail="Torrent file too large (max 10 MB)")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".torrent") as tmp:
            tmp.write(content)
            tmp.flush()
            tmp_path = tmp.name
        try:
            task_id = engine.add_torrent(tmp_path, torrent_data=content)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    elif source:
        source = source.strip()
        if not source.startswith("magnet:"):
            raise HTTPException(status_code=400, detail="Only magnet links are supported for the source parameter. Use file upload for .torrent files.")
        task_id = engine.add_torrent(source)
    else:
        raise HTTPException(status_code=400, detail="Provide 'source' (magnet URI) or upload a .torrent file")

    return {"id": task_id}


@router.get("/tasks", response_model=list[TaskStatus])
async def list_tasks(request: Request):
    engine = get_engine(request)
    return engine.get_all_status()


@router.get("/tasks/{task_id}", response_model=TaskStatus)
async def get_task(request: Request, task_id: str):
    engine = get_engine(request)
    try:
        return engine.get_status(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.delete("/tasks/{task_id}")
async def remove_task(request: Request, task_id: str, delete_files: bool = False):
    engine = get_engine(request)
    try:
        engine.remove_torrent(task_id, delete_files)
        return {"ok": True}
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/tasks/{task_id}/pause")
async def pause_task(request: Request, task_id: str):
    engine = get_engine(request)
    try:
        engine.pause(task_id)
        return {"ok": True}
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/tasks/{task_id}/resume")
async def resume_task(request: Request, task_id: str):
    engine = get_engine(request)
    try:
        engine.resume(task_id)
        return {"ok": True}
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.get("/tasks/{task_id}/files", response_model=list[FileInfo])
async def get_files(request: Request, task_id: str):
    engine = get_engine(request)
    try:
        return engine.get_files(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.put("/tasks/{task_id}/files/{file_index}/priority")
async def set_file_priority(request: Request, task_id: str, file_index: int, priority: int):
    engine = get_engine(request)
    try:
        engine.set_file_priority(task_id, file_index, priority)
        return {"ok": True}
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")
