# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for BT Downloader Windows desktop client."""
import importlib.util
from pathlib import Path

block_cipher = None

PROJECT_ROOT = Path('.')
BACKEND_DIR = PROJECT_ROOT / 'backend'
FRONTEND_DIST = PROJECT_ROOT / 'frontend' / 'dist'


def find_package_dir(name):
    """Find the installation directory of a Python package."""
    spec = importlib.util.find_spec(name)
    if spec and spec.origin:
        return str(Path(spec.origin).parent)
    return None


# libtorrent directory - search multiple locations
_lt_candidates = []
_lt_candidates.append(find_package_dir('libtorrent'))
_lt_candidates.append(str(PROJECT_ROOT / 'backend' / 'venv' / 'Lib' / 'site-packages' / 'libtorrent'))
_lt_candidates.append(str(PROJECT_ROOT / 'venv' / 'Lib' / 'site-packages' / 'libtorrent'))

LIBTORRENT_DIR = None
for _dir in _lt_candidates:
    if _dir and Path(_dir).is_dir() and (Path(_dir) / '__init__.cp312-win_amd64.pyd').exists():
        LIBTORRENT_DIR = _dir
        break

# Collect OpenSSL DLLs from the libtorrent directory
openssl_dlls = []
if LIBTORRENT_DIR:
    lt_path = Path(LIBTORRENT_DIR)
    for dll in ['libcrypto-1_1-x64.dll', 'libssl-1_1-x64.dll']:
        dll_path = lt_path / dll
        if dll_path.exists():
            openssl_dlls.append((str(dll_path), 'libtorrent'))

print(f"[SPEC] libtorrent dir: {LIBTORRENT_DIR}")
print(f"[SPEC] OpenSSL DLLs found: {len(openssl_dlls)}")
if not openssl_dlls:
    print("[SPEC] WARNING: No OpenSSL DLLs found! libtorrent will fail to load.")

a = Analysis(
    ['desktop.py'],
    pathex=[str(BACKEND_DIR)],
    binaries=openssl_dlls,
    datas=[
        (str(FRONTEND_DIST), 'frontend_dist'),
        ('assets/tray_icon.png', 'assets'),
    ],
    hiddenimports=[
        # uvicorn
        'uvicorn',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        # fastapi / starlette
        'fastapi',
        'starlette',
        'starlette.responses',
        'starlette.routing',
        'starlette.middleware',
        'starlette.middleware.cors',
        'starlette.staticfiles',
        'anyio',
        'anyio._backends._asyncio',
        # pydantic
        'pydantic',
        'pydantic.deprecated',
        'pydantic.deprecated.decorator',
        'pydantic_core',
        # backend modules
        'config',
        'engine',
        'models',
        'api',
        'api.tasks',
        'api.settings',
        'api.stream',
        'api.ws',
        'services',
        'services.tracker_updater',
        'services.task_store',
        # core deps
        'libtorrent',
        'httpx',
        'httpcore',
        'h11',
        'h2',
        'hpack',
        'websockets',
        'multipart',
        'email_validator',
        # desktop
        'webview',
        'webview.platforms',
        'webview.platforms.winforms',
        'pystray',
        'pystray._win32',
        'PIL',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 'numpy', 'scipy', 'pandas',
        'tkinter', 'PyQt5', 'PyQt6', 'PySide6',
        'IPython', 'notebook', 'jupyterlab',
        'setuptools', 'pkg_resources',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BT-Downloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='app.ico',
    disable_windowed_traceback=False,
    argv_emulation=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='BT-Downloader',
)
