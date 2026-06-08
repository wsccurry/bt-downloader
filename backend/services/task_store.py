"""Persistent task store for BT Downloader.

Saves task metadata (magnet URI / torrent file bytes + save path) to a JSON
file so tasks survive app restarts.
"""
import json
import logging
import os
import threading
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

STORE_PATH = Path.home() / ".bt-downloader" / "tasks.json"


class TaskStore:
    """Manages persistent task metadata on disk."""

    def __init__(self):
        self._path = STORE_PATH
        self._lock = threading.Lock()

    def _read(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            logger.exception("Failed to read task store")
            return []

    def _write(self, tasks: list[dict]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        try:
            tmp.write_text(
                json.dumps(tasks, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp.replace(self._path)
        except Exception:
            logger.exception("Failed to write task store")
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            raise

    def save_task(self, task_id: str, *, magnet: Optional[str] = None,
                  torrent_data: Optional[bytes] = None,
                  save_path: Optional[str] = None) -> None:
        """Persist a task so it can be restored after restart."""
        entry = {
            "id": task_id,
            "save_path": save_path,
        }
        if magnet:
            entry["magnet"] = magnet
        if torrent_data:
            import base64
            entry["torrent_b64"] = base64.b64encode(torrent_data).decode("ascii")

        with self._lock:
            tasks = self._read()
            for i, t in enumerate(tasks):
                if t.get("id") == task_id:
                    tasks[i] = entry
                    self._write(tasks)
                    return
            tasks.append(entry)
            self._write(tasks)

    def remove_task(self, task_id: str) -> None:
        """Remove a task from the store."""
        with self._lock:
            tasks = self._read()
            tasks = [t for t in tasks if t.get("id") != task_id]
            self._write(tasks)

    def load_all(self) -> list[dict]:
        """Load all persisted tasks."""
        return self._read()

    def clear(self) -> None:
        """Remove all tasks."""
        with self._lock:
            if self._path.exists():
                self._path.unlink(missing_ok=True)
