import logging
import libtorrent as lt
import threading
import time
from typing import Callable, Optional
from pathlib import Path

from config import AppConfig
from models import TaskStatus, FileInfo, STATE_MAP, TorrentState
from services.tracker_updater import TrackerUpdater

logger = logging.getLogger(__name__)


class TorrentEngine:
    _instance: Optional["TorrentEngine"] = None

    def __init__(self, config: AppConfig):
        self.config = config
        self.session: Optional[lt.session] = None
        self.handles: dict[str, lt.torrent_handle] = {}
        self._alert_callbacks: list[Callable] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        self._id_counter = 0

    @classmethod
    def get_instance(cls, config: AppConfig) -> "TorrentEngine":
        if cls._instance is None or cls._instance.session is None:
            cls._instance = cls(config)
        return cls._instance

    def start(self) -> None:
        sp = lt.settings_pack()

        sp.set_int(
            lt.settings_pack.alert_mask,
            int(
                lt.alert.category_t.error_notification
                | lt.alert.category_t.tracker_notification
                | lt.alert.category_t.status_notification
                | lt.alert.category_t.storage_notification
                | lt.alert.category_t.peer_notification
            ),
        )

        sp.set_str(lt.settings_pack.listen_interfaces, f"0.0.0.0:{self.config.listen_port}")

        enc_policy = {
            "prefer": int(lt.enc_policy.pe_enable),
            "force": int(lt.enc_policy.pe_forced),
            "disabled": int(lt.enc_policy.pe_disabled),
        }
        sp.set_int(lt.settings_pack.out_enc_policy, enc_policy[self.config.encryption_mode])
        sp.set_int(lt.settings_pack.in_enc_policy, enc_policy[self.config.encryption_mode])
        sp.set_int(lt.settings_pack.allowed_enc_level, int(lt.enc_level.pe_rc4))
        sp.set_bool(lt.settings_pack.prefer_rc4, True)

        sp.set_bool(lt.settings_pack.enable_outgoing_utp, self.config.enable_utp)
        sp.set_bool(lt.settings_pack.enable_incoming_utp, self.config.enable_utp)

        sp.set_bool(lt.settings_pack.enable_dht, self.config.enable_dht)
        sp.set_bool(lt.settings_pack.enable_lsd, self.config.enable_lsd)

        cache_blocks = (self.config.disk_cache_mb * 1024 * 1024) // 16384
        sp.set_int(lt.settings_pack.cache_size, cache_blocks)
        sp.set_int(lt.settings_pack.connections_limit, self.config.max_connections_global)
        sp.set_int(lt.settings_pack.active_downloads, self.config.active_downloads)
        sp.set_int(lt.settings_pack.download_rate_limit, self.config.download_rate_limit)
        sp.set_int(lt.settings_pack.upload_rate_limit, self.config.upload_rate_limit)

        self.session = lt.session(sp)

        self.tracker_updater = TrackerUpdater(self.config.tracker_list_url)
        if self.config.auto_update_trackers:
            self.tracker_updater.start()

        self._running = True
        self._thread = threading.Thread(target=self._alert_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        try:
            if self._thread:
                self._thread.join(timeout=5)
            if hasattr(self, "tracker_updater"):
                self.tracker_updater.stop()
            if self.session:
                self.session.pause()
                for task_id, h in self.handles.items():
                    if h.is_valid():
                        h.save_resume_data()
                time.sleep(1)
                del self.session
                self.session = None
        except Exception:
            logger.exception("Error during engine stop")
        finally:
            TorrentEngine._instance = None

    def _alert_loop(self) -> None:
        while self._running:
            if not self.session:
                time.sleep(0.1)
                continue
            with self._lock:
                alerts = self.session.pop_alerts()
            for alert in alerts:
                self._dispatch_alert(alert)
            time.sleep(0.1)

    def _dispatch_alert(self, alert: lt.alert) -> None:
        for cb in self._alert_callbacks:
            try:
                cb(alert)
            except Exception:
                logger.exception("Alert callback error")

    def on_alert(self, callback: Callable) -> None:
        self._alert_callbacks.append(callback)

    def add_torrent(self, source: str, save_path: Optional[str] = None) -> str:
        atp = lt.add_torrent_params()
        atp.save_path = save_path or self.config.download_dir

        source = source.strip()
        if source.startswith("magnet:"):
            atp.url = source
        else:
            torrent_path = Path(source)
            if not torrent_path.exists():
                raise FileNotFoundError(f"Torrent file not found: {source}")
            atp.ti = lt.torrent_info(str(torrent_path))

        with self._lock:
            handle = self.session.add_torrent(atp)
            self._id_counter += 1
            task_id = str(self._id_counter)
            self.handles[task_id] = handle
            if hasattr(self, 'tracker_updater'):
                for url in self.tracker_updater.get_trackers():
                    handle.add_tracker(lt.announce_entry(url))

        return task_id

    def add_trackers(self, task_id: str, trackers: list[str]) -> None:
        h = self._get_handle(task_id)
        for url in trackers:
            h.add_tracker(lt.announce_entry(url))

    def remove_torrent(self, task_id: str, delete_files: bool = False) -> None:
        with self._lock:
            h = self.handles.get(task_id)
            if not h or not h.is_valid():
                raise KeyError(f"Invalid task ID: {task_id}")
            self.session.remove_torrent(h, lt.session.delete_files if delete_files else 0)
            del self.handles[task_id]

    def pause(self, task_id: str) -> None:
        h = self._get_handle(task_id)
        h.unset_flags(lt.torrent_flags.auto_managed)
        h.pause()

    def resume(self, task_id: str) -> None:
        h = self._get_handle(task_id)
        h.set_flags(lt.torrent_flags.auto_managed)
        h.resume()

    def get_status(self, task_id: str) -> TaskStatus:
        h = self._get_handle(task_id)
        st = h.status()
        name = st.name if st.name else f"Torrent-{task_id}"

        state = STATE_MAP.get(st.state, TorrentState.UNKNOWN)
        if bool(st.flags & lt.torrent_flags.paused):
            state = TorrentState.PAUSED

        total_size = 0
        downloaded = 0
        if h.torrent_file():
            total_size = h.torrent_file().total_size()
        downloaded = st.total_done

        return TaskStatus(
            id=task_id,
            name=name,
            state=state,
            progress=round(st.progress, 4),
            download_rate=st.download_rate,
            upload_rate=st.upload_rate,
            seeds=st.num_seeds,
            peers=st.num_peers,
            total_size=total_size,
            downloaded=downloaded,
            save_path=st.save_path,
        )

    def get_all_status(self) -> list[TaskStatus]:
        with self._lock:
            items = list(self.handles.items())
        results = []
        for task_id, h in items:
            try:
                if not h.is_valid():
                    continue
                st = h.status()
                name = st.name if st.name else f"Torrent-{task_id}"
                state = STATE_MAP.get(st.state, TorrentState.UNKNOWN)
                if bool(st.flags & lt.torrent_flags.paused):
                    state = TorrentState.PAUSED
                total_size = 0
                if h.torrent_file():
                    total_size = h.torrent_file().total_size()
                results.append(TaskStatus(
                    id=task_id, name=name, state=state,
                    progress=round(st.progress, 4),
                    download_rate=st.download_rate, upload_rate=st.upload_rate,
                    seeds=st.num_seeds, peers=st.num_peers,
                    total_size=total_size, downloaded=st.total_done,
                    save_path=st.save_path,
                ))
            except Exception:
                pass
        return results

    def get_files(self, task_id: str) -> list[FileInfo]:
        h = self._get_handle(task_id)
        if not h.torrent_file():
            return []
        ti = h.torrent_file()
        priorities = h.get_file_priorities()
        file_progress = h.file_progress()
        files = []
        for i in range(ti.num_files()):
            fi = ti.file_at(i)
            size = fi.size
            prog = file_progress[i] / size if size > 0 else 0.0
            files.append(FileInfo(
                index=i,
                name=fi.path,
                size=size,
                progress=round(prog, 4),
                priority=priorities[i] if i < len(priorities) else 4,
            ))
        return files

    def set_file_priority(self, task_id: str, file_index: int, priority: int) -> None:
        h = self._get_handle(task_id)
        h.file_priority(file_index, priority)

    def sequential_download(self, task_id: str, enable: bool = True) -> None:
        h = self._get_handle(task_id)
        if enable:
            h.set_flags(lt.torrent_flags.sequential_download)
        else:
            h.unset_flags(lt.torrent_flags.sequential_download)

    def set_bandwidth_limit(self, direction: str, bytes_per_sec: int) -> None:
        if not self.session:
            return
        if direction == "download":
            self.config.download_rate_limit = bytes_per_sec
            sp = lt.settings_pack()
            sp.set_int(lt.settings_pack.download_rate_limit, bytes_per_sec)
            self.session.apply_settings(sp)
        elif direction == "upload":
            self.config.upload_rate_limit = bytes_per_sec
            sp = lt.settings_pack()
            sp.set_int(lt.settings_pack.upload_rate_limit, bytes_per_sec)
            self.session.apply_settings(sp)

    def get_handle_for_stream(self, task_id: str) -> lt.torrent_handle:
        return self._get_handle(task_id)

    def read_piece(self, task_id: str, piece_index: int) -> None:
        h = self._get_handle(task_id)
        h.read_piece(piece_index)

    def set_piece_deadline(self, task_id: str, piece_index: int, deadline_ms: int) -> None:
        h = self._get_handle(task_id)
        h.set_piece_deadline(piece_index, deadline_ms)

    def pop_alerts(self) -> list:
        if not self.session:
            return []
        with self._lock:
            return self.session.pop_alerts()

    def _get_handle(self, task_id: str) -> lt.torrent_handle:
        with self._lock:
            h = self.handles.get(task_id)
        if not h or not h.is_valid():
            raise KeyError(f"Invalid task ID: {task_id}")
        return h
