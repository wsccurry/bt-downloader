import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from models import TaskStatus, FileInfo

router = APIRouter()


def get_engine(request: Request):
    return request.app.state.engine


class AddTorrentRequest(BaseModel):
    source: str
    save_path: Optional[str] = None


@router.post("/tasks")
async def add_task(
    request: Request,
    source: Optional[str] = Form(None),
    save_path: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    engine = get_engine(request)

    if file:
        suffix = ".torrent"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        try:
            task_id = engine.add_torrent(tmp_path, save_path)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    elif source:
        task_id = engine.add_torrent(source, save_path)
    else:
        raise HTTPException(status_code=400, detail="Provide 'source' (magnet/path) or upload a .torrent file")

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
