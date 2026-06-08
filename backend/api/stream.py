import asyncio
import logging
import time
import libtorrent as lt
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

router = APIRouter()

STREAM_TIMEOUT = 60

MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".wav": "audio/wav",
    ".webm": "video/webm",
}


def _detect_content_type(filename: str) -> str:
    lower = filename.lower()
    for ext, ct in MEDIA_TYPES.items():
        if lower.endswith(ext):
            return ct
    return "application/octet-stream"


def _parse_range(range_header: str, file_size: int):
    start_byte = 0
    end_byte = file_size - 1
    if not range_header:
        return start_byte, end_byte

    try:
        unit, spec = range_header.strip().split("=", 1)
        if unit.strip() != "bytes":
            return start_byte, end_byte
        parts = spec.strip().split("-", 1)
        if parts[0]:
            start_byte = int(parts[0])
        else:
            start_byte = 0
        if parts[1]:
            end_byte = int(parts[1])
        else:
            end_byte = file_size - 1
    except (ValueError, IndexError):
        return 0, file_size - 1

    if start_byte < 0:
        start_byte = 0
    if end_byte >= file_size:
        end_byte = file_size - 1
    if start_byte > end_byte:
        return 0, file_size - 1
    return start_byte, end_byte


@router.get("/tasks/{task_id}/stream/{file_index}")
async def stream_file(request: Request, task_id: str, file_index: int):
    engine = request.app.state.engine

    try:
        h = engine.get_handle_for_stream(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")

    if not h.torrent_file():
        raise HTTPException(status_code=400, detail="Metadata not ready yet")

    ti = h.torrent_file()
    if file_index < 0 or file_index >= ti.num_files():
        raise HTTPException(status_code=400, detail="Invalid file index")

    fi = ti.file_at(file_index)
    file_size = fi.size
    if file_size == 0:
        raise HTTPException(status_code=400, detail="File is empty")

    file_offset = fi.offset
    piece_length = ti.piece_length()
    start_piece = file_offset // piece_length
    end_piece = (file_offset + file_size - 1) // piece_length

    engine.sequential_download(task_id, enable=True)

    for i in range(start_piece, min(start_piece + 20, end_piece + 1)):
        engine.set_piece_deadline(task_id, i, (i - start_piece) * 200)

    content_type = _detect_content_type(fi.path)

    range_header = request.headers.get("range")
    start_byte, end_byte = _parse_range(range_header, file_size)
    content_length = end_byte - start_byte + 1

    req_start_piece = (file_offset + start_byte) // piece_length
    req_end_piece = (file_offset + end_byte) // piece_length

    for i in range(req_start_piece, min(req_start_piece + 30, req_end_piece + 1)):
        engine.set_piece_deadline(task_id, i, (i - req_start_piece) * 100)

    captured_handle = h

    # Shared state between callback and generator
    pending_pieces: dict[int, bytes] = {}
    piece_event = asyncio.Event()

    def on_piece_alert(alert):
        if isinstance(alert, lt.read_piece_alert) and not alert.error:
            if alert.handle == captured_handle:
                pending_pieces[alert.piece] = bytes(alert.buffer[:alert.size])
                piece_event.set()

    engine.on_alert(on_piece_alert)

    async def generate():
        nonlocal pending_pieces
        next_to_yield = req_start_piece
        last_progress = time.monotonic()

        for i in range(next_to_yield, min(next_to_yield + 5, req_end_piece + 1)):
            try:
                engine.read_piece(task_id, i)
            except KeyError:
                return

        try:
            while next_to_yield <= req_end_piece:
                if next_to_yield in pending_pieces:
                    data = pending_pieces.pop(next_to_yield)

                    piece_start = next_to_yield * piece_length - file_offset
                    trim_start = max(0, start_byte - piece_start)
                    trim_end = min(len(data) - 1, end_byte - piece_start)
                    if trim_start <= trim_end:
                        yield data[trim_start:trim_end + 1]

                    next_to_yield += 1
                    last_progress = time.monotonic()

                    ahead = next_to_yield + 5
                    if ahead <= req_end_piece:
                        engine.read_piece(task_id, ahead)
                    continue

                if time.monotonic() - last_progress > STREAM_TIMEOUT:
                    logger.warning("Stream timeout for task %s at piece %d", task_id, next_to_yield)
                    return

                if len(pending_pieces) > 20:
                    to_discard = [k for k in pending_pieces if k < next_to_yield]
                    for k in to_discard:
                        del pending_pieces[k]

                try:
                    await asyncio.wait_for(piece_event.wait(), timeout=0.1)
                except asyncio.TimeoutError:
                    pass
                piece_event.clear()
        finally:
            engine.remove_alert_callback(on_piece_alert)
            try:
                engine.sequential_download(task_id, enable=False)
            except KeyError:
                pass

    headers = {
        "Content-Type": content_type,
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Cache-Control": "no-cache",
    }
    if range_header:
        headers["Content-Range"] = f"bytes {start_byte}-{end_byte}/{file_size}"

    return StreamingResponse(
        generate(),
        status_code=206 if range_header else 200,
        headers=headers,
    )
