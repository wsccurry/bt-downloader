import asyncio
import libtorrent as lt
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse

router = APIRouter()


def get_engine(request: Request):
    return request.app.state.engine


@router.get("/tasks/{task_id}/stream/{file_index}")
async def stream_file(request: Request, task_id: str, file_index: int):
    engine = get_engine(request)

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
    file_offset = fi.offset
    piece_length = ti.piece_length()
    start_piece = file_offset // piece_length
    end_piece = (file_offset + file_size - 1) // piece_length

    engine.sequential_download(task_id, enable=True)

    for i in range(start_piece, min(start_piece + 20, end_piece + 1)):
        engine.set_piece_deadline(task_id, i, (i - start_piece) * 200)

    file_name = fi.path.lower()
    content_type = "video/mp4"
    if file_name.endswith(".mkv"):
        content_type = "video/x-matroska"
    elif file_name.endswith(".avi"):
        content_type = "video/x-msvideo"
    elif file_name.endswith(".mp3"):
        content_type = "audio/mpeg"
    elif file_name.endswith(".flac"):
        content_type = "audio/flac"

    range_header = request.headers.get("range")
    if range_header:
        range_spec = range_header.strip().split("=")[-1]
        parts = range_spec.split("-")
        start_byte = int(parts[0]) if parts[0] else 0
        end_byte = int(parts[1]) if parts[1] else file_size - 1
    else:
        start_byte = 0
        end_byte = file_size - 1

    content_length = end_byte - start_byte + 1

    req_start_piece = (file_offset + start_byte) // piece_length
    req_end_piece = (file_offset + end_byte) // piece_length

    for i in range(req_start_piece, min(req_start_piece + 30, req_end_piece + 1)):
        engine.set_piece_deadline(task_id, i, (i - req_start_piece) * 100)

    async def generate():
        current_piece = req_start_piece
        pending_pieces: dict[int, bytes] = {}
        next_to_yield = current_piece

        for i in range(current_piece, min(current_piece + 5, req_end_piece + 1)):
            engine.read_piece(task_id, i)

        while next_to_yield <= req_end_piece:
            if next_to_yield in pending_pieces:
                data = pending_pieces.pop(next_to_yield)

                piece_start = next_to_yield * piece_length - file_offset
                piece_end = piece_start + len(data) - 1

                trim_start = max(0, start_byte - piece_start)
                trim_end = min(len(data) - 1, end_byte - piece_start)
                if trim_start <= trim_end:
                    yield data[trim_start:trim_end + 1]

                next_to_yield += 1

                ahead = next_to_yield + 5
                if ahead <= req_end_piece:
                    engine.read_piece(task_id, ahead)
                continue

            alerts = engine.session.pop_alerts()
            for alert in alerts:
                if isinstance(alert, lt.read_piece_alert) and not alert.error:
                    for tid, handle in engine.handles.items():
                        if handle.is_valid() and alert.handle == handle:
                            pending_pieces[alert.piece] = bytes(alert.buffer[:alert.size])
                            break

            await asyncio.sleep(0.05)

    headers = {
        "Content-Type": content_type,
        "Accept-Ranges": "bytes",
        "Content-Range": f"bytes {start_byte}-{end_byte}/{file_size}",
        "Content-Length": str(content_length),
        "Cache-Control": "no-cache",
    }

    return StreamingResponse(
        generate(),
        status_code=206 if range_header else 200,
        headers=headers,
    )
