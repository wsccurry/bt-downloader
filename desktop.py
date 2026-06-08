"""BT Downloader - Desktop entry point.

Starts the FastAPI backend in a background thread and opens a native
pyWebView window. Minimizes to system tray on close.
"""
import ctypes
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

APP_NAME = "BT Downloader"
DEFAULT_PORT = 8088

# Log to file in frozen mode for debugging
if getattr(sys, "frozen", False):
    log_dir = Path.home() / ".bt-downloader"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_dir / "desktop.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
else:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
logger = logging.getLogger(__name__)


def ensure_single_instance():
    """Prevent multiple instances using a Windows named mutex."""
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, "BTDownloader_SingleInstance")
    if ctypes.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return False
    return True


def find_available_port(preferred=DEFAULT_PORT):
    """Check if the preferred port is available, fallback to a random one."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]


def resolve_static_dir():
    """Find frontend/dist in frozen (PyInstaller) or development mode."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "frontend_dist"
    return Path(__file__).parent / "frontend" / "dist"


def setup_backend_path():
    """Add backend/ to sys.path in development mode."""
    if not getattr(sys, "frozen", False):
        backend_dir = Path(__file__).parent / "backend"
        if str(backend_dir) not in sys.path:
            sys.path.insert(0, str(backend_dir))


def check_webview2():
    """Check if WebView2 runtime is installed, offer to install if missing."""
    try:
        import webview
        # Try to create a test window to verify WebView2 works
        return True
    except Exception:
        pass

    # Check registry for WebView2
    import winreg
    try:
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        )
        winreg.CloseKey(key)
        return True
    except OSError:
        pass

    try:
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        )
        winreg.CloseKey(key)
        return True
    except OSError:
        pass

    return False


def install_webview2():
    """Download and install WebView2 runtime bootstrapper."""
    import tempfile
    import urllib.request

    bootstrapper_url = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
    tmp = tempfile.mkdtemp()
    installer = os.path.join(tmp, "MicrosoftEdgeWebview2Setup.exe")

    # Show console message
    print("WebView2 runtime is required. Downloading installer...")

    try:
        urllib.request.urlretrieve(bootstrapper_url, installer)
        subprocess.run([installer, "/install"], check=True)
        return True
    except Exception as e:
        logger.exception("Failed to install WebView2")
        ctypes.windll.user32.MessageBoxW(
            0,
            f"Failed to install WebView2: {e}\n\n"
            "Please download manually from:\n"
            "https://developer.microsoft.com/en-us/microsoft-edge/webview2/",
            APP_NAME,
            0x10,
        )
        return False


def show_error(title, message):
    """Show a Windows message box with an error."""
    logger.error("%s: %s", title, message)
    try:
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
    except Exception:
        print(f"{title}: {message}")


def start_server_thread(port, ready_event, error_event, controller=None):
    """Run uvicorn in a background thread."""
    try:
        import uvicorn
        from main import app

        config = uvicorn.Config(
            app=app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            ws_ping_interval=30,
            ws_ping_timeout=60,
        )
        server = uvicorn.Server(config)

        if controller:
            controller._server = server

        def wait_and_signal():
            while not server.started:
                time.sleep(0.1)
            ready_event.set()
            logger.info("Server ready event set")

        signal_thread = threading.Thread(target=wait_and_signal, daemon=True)
        signal_thread.start()

        server.run()
    except Exception:
        logger.exception("Server thread failed")
        error_event.set()


def wait_for_server(port, timeout=15.0):
    """Poll /api/stats until the server responds or timeout."""
    import httpx

    url = f"http://127.0.0.1:{port}/api/stats"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(url, timeout=1.0)
            if resp.status_code == 200:
                return True
        except (httpx.ConnectError, httpx.TimeoutException):
            pass
        time.sleep(0.25)
    return False


class AppController:
    """Manages the desktop app lifecycle: window, tray, server."""

    def __init__(self, port):
        self.port = port
        self._should_exit = False
        self.window = None
        self.tray_icon = None
        self._server = None

    def _shutdown(self):
        """Gracefully stop engine and server."""
        try:
            from main import app
            engine = getattr(app.state, "engine", None)
            if engine:
                engine.stop()
                logger.info("Engine stopped")
        except Exception:
            logger.exception("Error stopping engine")
        if self._server:
            self._server.should_exit = True

    def create_tray_icon(self):
        """Create a system tray icon with Show/Exit menu."""
        import pystray
        from PIL import Image

        if getattr(sys, "frozen", False):
            icon_path = Path(sys._MEIPASS) / "assets" / "tray_icon.png"
        else:
            icon_path = Path(__file__).parent / "assets" / "tray_icon.png"

        if icon_path.exists():
            image = Image.open(icon_path)
        else:
            image = Image.new("RGBA", (64, 64), (66, 133, 244, 255))

        def on_show(icon, item):
            if self.window:
                self.window.restore()

        def on_exit(icon, item):
            self._should_exit = True
            self._shutdown()
            icon.stop()
            if self.window:
                self.window.show()
                self.window.destroy()

        menu = pystray.Menu(
            pystray.MenuItem(f"Show {APP_NAME}", on_show, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", on_exit),
        )
        self.tray_icon = pystray.Icon("bt-downloader", image, APP_NAME, menu)

    def on_closing(self):
        """Minimize to tray instead of closing."""
        if self._should_exit:
            return  # Allow close
        # Minimize to tray
        if self.tray_icon:
            self.tray_icon.notify("Running in the tray.", "Minimized")
        self.window.minimize()

    def run(self):
        """Main entry point for the desktop application."""
        # Setup paths and env
        static_dir = resolve_static_dir()
        os.environ["BT_STATIC_DIR"] = str(static_dir)
        setup_backend_path()

        # Start backend server
        ready_event = threading.Event()
        error_event = threading.Event()
        server_thread = threading.Thread(
            target=start_server_thread,
            args=(self.port, ready_event, error_event, self),
            daemon=True,
        )
        server_thread.start()

        # Wait for server or error
        start_time = time.monotonic()
        while not ready_event.is_set() and not error_event.is_set():
            if time.monotonic() - start_time > 15.0:
                show_error(APP_NAME, "Server failed to start within 15 seconds.\nCheck log: ~/.bt-downloader/desktop.log")
                sys.exit(1)
            time.sleep(0.1)

        if error_event.is_set():
            show_error(APP_NAME, "Server exited with error.\nCheck log: ~/.bt-downloader/desktop.log")
            sys.exit(1)

        logger.info("Server started on port %d", self.port)

        # Fallback: also poll the HTTP endpoint
        if not wait_for_server(self.port, timeout=10.0):
            logger.warning("Server started but HTTP not responding")

        # Create tray icon
        self.create_tray_icon()
        tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        tray_thread.start()

        # Create main window
        import webview

        self.window = webview.create_window(
            title=APP_NAME,
            url=f"http://127.0.0.1:{self.port}",
            width=1200,
            height=800,
            min_size=(900, 600),
            text_select=True,
        )
        self.window.events.closing += self.on_closing

        # Block main thread — focus=True brings window to foreground
        webview.start(debug=False, http_server=False)


def main():
    if not ensure_single_instance():
        show_error(APP_NAME, f"{APP_NAME} is already running.")
        sys.exit(0)

    # Check WebView2 runtime
    if not check_webview2():
        result = ctypes.windll.user32.MessageBoxW(
            0,
            "BT Downloader requires Microsoft Edge WebView2 runtime.\n\n"
            "Click OK to download and install it automatically.",
            APP_NAME,
            0x41,  # MB_OKCANCEL + MB_ICONWARNING
        )
        if result == 1:  # OK
            if install_webview2():
                ctypes.windll.user32.MessageBoxW(
                    0,
                    "WebView2 installed successfully.\nPlease restart BT Downloader.",
                    APP_NAME,
                    0x40,
                )
            sys.exit(0)
        else:
            sys.exit(0)

    port = find_available_port()
    os.environ["BT_PORT"] = str(port)
    logger.info("Starting %s on port %d", APP_NAME, port)

    controller = AppController(port)

    import atexit
    atexit.register(controller._shutdown)

    controller.run()


if __name__ == "__main__":
    main()
