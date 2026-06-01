import threading
import time
from typing import Optional
import httpx


class TrackerUpdater:
    def __init__(self, url: str, update_interval: int = 3600):
        self.url = url
        self.update_interval = update_interval
        self.trackers: list[str] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._update_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)

    def _update_loop(self) -> None:
        self._fetch_trackers()
        while self._running:
            time.sleep(self.update_interval)
            self._fetch_trackers()

    def _fetch_trackers(self) -> None:
        try:
            resp = httpx.get(self.url, timeout=15)
            if resp.status_code == 200:
                lines = resp.text.strip().splitlines()
                self.trackers = [l.strip() for l in lines if l.strip()]
        except Exception:
            pass

    def get_trackers(self) -> list[str]:
        return self.trackers
