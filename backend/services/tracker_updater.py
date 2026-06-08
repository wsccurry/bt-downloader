import logging
import threading
import time
from typing import Optional
import httpx

logger = logging.getLogger(__name__)

FALLBACK_TRACKERS = [
    "https://tracker.bt4g.com:443/announce",
    "https://tracker.zhuqiy.com:443/announce",
    "https://tracker.yemekyedim.com:443/announce",
    "https://tracker.pmman.tech:443/announce",
    "https://tracker.leechshield.link:443/announce",
    "https://tracker.gcrenwp.top:443/announce",
    "https://tracker.7471.top:443/announce",
    "https://tr.zukizuki.org:443/announce",
    "https://tracker.lilithraws.org:443/announce",
    "https://tracker.tamersunion.org:443/announce",
    "https://tracker1.520.jp:443/announce",
    "https://tracker.kuroy.me:443/announce",
    "https://trackme.theom.nz:443/announce",
    "https://tracker.nanoha.org:443/announce",
    "https://tracker.loligirl.cn:443/announce",
    "https://1337.abcvg.info:443/announce",
    "https://t.213891.xyz:443/announce",
    "https://torrents.tmtime.dev:443/announce",
    "https://tr.abiir.top:443/announce",
    "https://004430.xyz:443/announce",
    "https://021912.xyz:443/announce",
    "https://banananetwork.qzz.io:443/announce",
    "https://open.ftorrent.com:443/announce",
    "https://tr.nyacat.pw:443/announce",
]

TRACKER_SOURCES = [
    # XIU2 - all trackers (current default)
    "https://cdn.jsdelivr.net/gh/XIU2/TrackersListCollection@master/all.txt",
    # ngosang - best trackers (curated, high uptime)
    "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_best.txt",
    # ngosang - all trackers
    "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_all.txt",
    # XIU2 - best trackers
    "https://cdn.jsdelivr.net/gh/XIU2/TrackersListCollection@master/best.txt",
]


class TrackerUpdater:
    def __init__(self, url: str, update_interval: int = 3600):
        self.url = url
        self.update_interval = update_interval
        self._trackers: list[str] = list(FALLBACK_TRACKERS)
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._update_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None

    def _update_loop(self) -> None:
        for attempt in range(3):
            if self._fetch_trackers():
                break
            time.sleep(5)
        while self._running:
            time.sleep(self.update_interval)
            self._fetch_trackers()

    def _fetch_from_url(self, url: str) -> list[str]:
        """Fetch tracker list from a single URL."""
        try:
            resp = httpx.get(url, timeout=15, follow_redirects=True)
            if resp.status_code == 200:
                lines = resp.text.strip().splitlines()
                return [l.strip() for l in lines if l.strip()]
        except Exception:
            logger.debug("Failed to fetch trackers from %s", url)
        return []

    def _fetch_trackers(self) -> bool:
        """Fetch and merge trackers from all sources."""
        seen: set[str] = set()
        ordered: list[str] = []

        # Primary source (user-configured URL) — highest priority
        primary = self._fetch_from_url(self.url)
        for t in primary:
            if t not in seen:
                seen.add(t)
                ordered.append(t)

        # Additional sources for broader coverage
        for source_url in TRACKER_SOURCES:
            if source_url == self.url:
                continue
            trackers = self._fetch_from_url(source_url)
            for t in trackers:
                if t not in seen:
                    seen.add(t)
                    ordered.append(t)

        if ordered:
            self._trackers = ordered
            logger.info("Updated tracker list: %d trackers (from %d sources)",
                        len(self._trackers), 1 + len(TRACKER_SOURCES))
            return True

        logger.warning("Failed to fetch trackers from all sources")
        return False

    def get_trackers(self) -> list[str]:
        return list(self._trackers)

    def get_https_trackers(self) -> list[str]:
        return [t for t in self._trackers if t.startswith("https://")]
