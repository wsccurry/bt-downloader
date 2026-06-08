import logging
import libtorrent as lt
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from config import AppConfig, detect_runtime
from models import TaskStatus, FileInfo, STATE_MAP, TorrentState
from services.tracker_updater import TrackerUpdater
from services.task_store import TaskStore

logger = logging.getLogger(__name__)


class TorrentEngine:
    _instance: Optional["TorrentEngine"] = None

    def __init__(self, config: AppConfig):
        self.config = config
        self.runtime: str = detect_runtime()
        self.session: Optional[lt.session] = None
        self.handles: dict[str, lt.torrent_handle] = {}
        self._alert_callbacks: list[Callable] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        self._id_counter = 0
        self.task_store = TaskStore()

    @classmethod
    def get_instance(cls, config: AppConfig) -> "TorrentEngine":
        if cls._instance is None or cls._instance.session is None:
            cls._instance = cls(config)
        return cls._instance

    def start(self) -> None:
        in_docker = self.runtime == "docker"
        if in_docker:
            logger.info("Docker environment detected - disabling DHT, uTP, LSD")

        settings = lt.default_settings()
        settings.update({
            "alert_mask": int(
                lt.alert.category_t.error_notification
                | lt.alert.category_t.tracker_notification
                | lt.alert.category_t.status_notification
                | lt.alert.category_t.storage_notification
                | lt.alert.category_t.peer_notification
            ),
            "listen_interfaces": f"0.0.0.0:{self.config.listen_port}",
            "out_enc_policy": int(lt.enc_policy.pe_enabled),
            "in_enc_policy": int(lt.enc_policy.pe_enabled),
            "allowed_enc_level": int(lt.enc_level.pe_rc4),
            "prefer_rc4": True,
            "enable_outgoing_utp": self.config.enable_utp and not in_docker,
            "enable_incoming_utp": self.config.enable_utp and not in_docker,
            "enable_dht": self.config.enable_dht and not in_docker,
            "enable_lsd": self.config.enable_lsd and not in_docker,
            "cache_size": (self.config.disk_cache_mb * 1024 * 1024) // 16384,
            "connections_limit": self.config.max_connections_global,
            "active_downloads": self.config.active_downloads,
            "download_rate_limit": self.config.download_rate_limit,
            "upload_rate_limit": self.config.upload_rate_limit,
            "validate_https_trackers": False,
            "ssrf_mitigation": False if in_docker else self.config.ssrf_mitigation,
            "announce_to_all_trackers": True,
            "announce_to_all_tiers": True,
            # Performance tuning
            "aio_threads": 16,
            "max_queued_disk_bytes": 7340032,
            "file_pool_size": 100,
            "connection_speed": 200,
            "torrent_connect_boost": 60,
            "send_buffer_watermark": 3145728,
            "send_buffer_low_watermark": 81920,
            "send_buffer_watermark_factor": 150,
            "recv_socket_buffer_size": 1048576,
            "send_socket_buffer_size": 1048576,
            "max_out_request_queue": 1500,
            "piece_extent_affinity": True,
            "suggest_mode": int(lt.suggest_mode_t.suggest_read_cache),
        })
        enc_policy = {
            "prefer": int(lt.enc_policy.pe_enabled),
            "force": int(lt.enc_policy.pe_forced),
            "disabled": int(lt.enc_policy.pe_disabled),
        }
        settings["out_enc_policy"] = enc_policy[self.config.encryption_mode]
        settings["in_enc_policy"] = enc_policy[self.config.encryption_mode]

        self.session = lt.session(lt.session_params())
        self.session.apply_settings(settings)

        self.tracker_updater = TrackerUpdater(self.config.tracker_list_url)
        if self.config.auto_update_trackers:
            self.tracker_updater.start()

        self._running = True
        self._thread = threading.Thread(target=self._alert_loop, daemon=True)
        self._thread.start()

        self._restore_tasks()

    def stop(self) -> None:
        self._running = False
        try:
            if self._thread:
                self._thread.join(timeout=5)
            if hasattr(self, "tracker_updater"):
                self.tracker_updater.stop()
            if self.session:
                self.session.pause()
                valid_handles = [
                    h for h in self.handles.values() if h.is_valid()
                ]
                for h in valid_handles:
                    h.save_resume_data()
                # Wait for resume data alerts
                deadline = time.monotonic() + 5.0
                saved = set()
                while time.monotonic() < deadline and len(saved) < len(valid_handles):
                    alerts = self.session.pop_alerts()
                    for alert in alerts:
                        if isinstance(alert, (lt.save_resume_data_alert,
                                              lt.save_resume_data_failed_alert)):
                            saved.add(id(alert.handle))
                    if len(saved) < len(valid_handles):
                        time.sleep(0.05)
                logger.info("Saved resume data for %d/%d torrents",
                            len(saved), len(valid_handles))
                del self.session
                self.session = None
        except Exception:
            logger.exception("Error during engine stop")
        finally:
            TorrentEngine._instance = None

    def get_runtime_info(self) -> dict:
        in_docker = self.runtime == "docker"
        info = {
            "runtime": self.runtime,
            "platform": sys.platform,
        }
        if self.session:
            try:
                lt_settings = self.session.get_settings()
                info["dht_enabled"] = lt_settings.get("enable_dht", False)
                info["utp_enabled"] = lt_settings.get("enable_outgoing_utp", False)
                info["lsd_enabled"] = lt_settings.get("enable_lsd", False)
                info["ssrf_mitigation"] = lt_settings.get("ssrf_mitigation", True)
                info["connections_limit"] = lt_settings.get("connections_limit", 200)
                info["active_downloads"] = lt_settings.get("active_downloads", 3)
                info["cache_size_mb"] = lt_settings.get("cache_size", 0) * 16384 // (1024 * 1024)
                info["download_rate_limit"] = lt_settings.get("download_rate_limit", 0)
                info["upload_rate_limit"] = lt_settings.get("upload_rate_limit", 0)
            except Exception:
                info.update({
                    "dht_enabled": self.config.enable_dht and not in_docker,
                    "utp_enabled": self.config.enable_utp and not in_docker,
                    "lsd_enabled": self.config.enable_lsd and not in_docker,
                    "ssrf_mitigation": False if in_docker else self.config.ssrf_mitigation,
                })
        else:
            info.update({
                "dht_enabled": self.config.enable_dht and not in_docker,
                "utp_enabled": self.config.enable_utp and not in_docker,
                "lsd_enabled": self.config.enable_lsd and not in_docker,
                "ssrf_mitigation": False if in_docker else self.config.ssrf_mitigation,
            })
        info["dht_disabled_reason"] = "Docker 环境下 UDP 不可用" if in_docker and self.config.enable_dht else (None if self.config.enable_dht else "用户已关闭")
        info["utp_disabled_reason"] = "Docker 环境下 UDP 不可用" if in_docker and self.config.enable_utp else (None if self.config.enable_utp else "用户已关闭")
        info["lsd_disabled_reason"] = "Docker 环境下 UDP 不可用" if in_docker and self.config.enable_lsd else (None if self.config.enable_lsd else "用户已关闭")
        return info

    def _alert_loop(self) -> None:
        while self._running:
            if not self.session:
                time.sleep(0.1)
                continue
            alerts = self.session.pop_alerts()
            for alert in alerts:
                self._dispatch_alert(alert)
            if alerts:
                continue
            time.sleep(0.05)

    def _dispatch_alert(self, alert: lt.alert) -> None:
        msg = alert.message()
        cat = type(alert).__name__
        if "error" in cat.lower() or "failed" in msg.lower() or "tracker" in cat.lower():
            logger.warning("Alert [%s]: %s", cat, msg)
        for cb in self._alert_callbacks:
            try:
                cb(alert)
            except Exception:
                logger.exception("Alert callback error")

    def on_alert(self, callback: Callable) -> None:
        self._alert_callbacks.append(callback)

    def remove_alert_callback(self, callback: Callable) -> None:
        try:
            self._alert_callbacks.remove(callback)
        except ValueError:
            pass

    def add_torrent(self, source: str, save_path: Optional[str] = None,
                    torrent_data: Optional[bytes] = None) -> str:
        atp = lt.add_torrent_params()
        atp.save_path = save_path or self.config.download_dir

        source = source.strip()
        is_magnet = source.startswith("magnet:")
        if is_magnet:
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
            handle.set_max_connections(self.config.max_connections_per_torrent)
            if hasattr(self, 'tracker_updater'):
                if self.runtime == "docker":
                    trackers = self.tracker_updater.get_https_trackers()
                else:
                    trackers = self.tracker_updater.get_trackers()
                for i, url in enumerate(trackers):
                    handle.add_tracker({'url': url, 'tier': i // 10})

        # Persist task for restart recovery
        self.task_store.save_task(
            task_id,
            magnet=source if is_magnet else None,
            torrent_data=torrent_data if not is_magnet else None,
            save_path=atp.save_path,
        )

        return task_id

    def add_trackers(self, task_id: str, trackers: list[str]) -> None:
        h = self._get_handle(task_id)
        for i, url in enumerate(trackers):
            h.add_tracker({'url': url, 'tier': i // 10})

    def remove_torrent(self, task_id: str, delete_files: bool = False) -> None:
        with self._lock:
            h = self.handles.get(task_id)
            if not h or not h.is_valid():
                raise KeyError(f"Invalid task ID: {task_id}")
            options = lt.session.delete_files if delete_files else 0
            self.session.remove_torrent(h, options)
            del self.handles[task_id]
        self.task_store.remove_task(task_id)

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
            self.session.apply_settings({"download_rate_limit": bytes_per_sec})
        elif direction == "upload":
            self.config.upload_rate_limit = bytes_per_sec
            self.session.apply_settings({"upload_rate_limit": bytes_per_sec})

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

    def _restore_tasks(self) -> None:
        """Re-add persisted tasks from previous session."""
        import base64
        import tempfile

        saved = self.task_store.load_all()
        if not saved:
            return

        # Clear store — we'll re-save only successfully restored tasks
        self.task_store.clear()
        restored = 0

        for entry in saved:
            task_id_old = entry.get("id", "")
            save_path = entry.get("save_path") or self.config.download_dir
            magnet = entry.get("magnet")
            torrent_b64 = entry.get("torrent_b64")

            try:
                if magnet:
                    new_id = self.add_torrent(magnet, save_path=save_path)
                elif torrent_b64:
                    data = base64.b64decode(torrent_b64)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".torrent") as tmp:
                        tmp.write(data)
                        tmp_path = tmp.name
                    try:
                        new_id = self.add_torrent(tmp_path, save_path=save_path, torrent_data=data)
                    finally:
                        Path(tmp_path).unlink(missing_ok=True)
                else:
                    logger.warning("Skipping task %s: no magnet or torrent data", task_id_old)
                    continue

                logger.info("Restored task %s -> %s", task_id_old, new_id)
                restored += 1
            except Exception:
                logger.exception("Failed to restore task %s", task_id_old)

        if restored:
            logger.info("Restored %d/%d tasks", restored, len(saved))
