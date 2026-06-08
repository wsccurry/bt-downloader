@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
echo ============================================
echo   BT Downloader - Windows Build Script
echo ============================================
echo.

set "APP_VERSION=1.0.0"
set "PYTHON=python"

REM === Step 1: Check prerequisites ===
echo [1/5] Checking prerequisites...

%PYTHON% --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    pause
    exit /b 1
)

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm not found. Install Node.js 20+.
    pause
    exit /b 1
)

REM Install desktop deps if missing
%PYTHON% -c "import pywebview" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing desktop dependencies...
    %PYTHON% -m pip install pywebview pystray Pillow pyinstaller -q
)

REM Install backend deps
%PYTHON% -c "import libtorrent" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing backend dependencies...
    %PYTHON% -m pip install -r backend\requirements.txt -q
)

echo [OK] Prerequisites ready.

REM === Step 2: Build frontend ===
echo.
echo [2/5] Building frontend...
cd frontend
call npm install >nul 2>&1
call npm run build
cd ..
if not exist "frontend\dist\index.html" (
    echo [ERROR] Frontend build failed.
    pause
    exit /b 1
)
echo [OK] Frontend built.

REM === Step 3: Run PyInstaller ===
echo.
echo [3/5] Running PyInstaller...
REM Use venv Python (has libtorrent + OpenSSL DLLs)
if exist "backend\venv\Scripts\python.exe" (
    echo [INFO] Using venv Python for PyInstaller
    "backend\venv\Scripts\python.exe" -m PyInstaller bt-downloader.spec --noconfirm --clean
) else (
    echo [INFO] Using system Python for PyInstaller
    %PYTHON% -m PyInstaller bt-downloader.spec --noconfirm --clean
)
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)
echo [OK] PyInstaller build complete.

REM === Step 4: Create installer (optional) ===
echo.
echo [4/5] Creating installer...
set "ISCC="
where iscc >nul 2>&1
if not errorlevel 1 (
    set "ISCC=iscc"
) else (
    if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
        set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    )
)

if defined ISCC (
    "!ISCC!" /DAppVersion=%APP_VERSION% installer.iss
    if errorlevel 1 (
        echo [WARN] Inno Setup failed. Portable build is still available.
    ) else (
        echo [OK] Installer created: output\BT-Downloader-Setup-%APP_VERSION%.exe
    )
) else (
    echo [SKIP] Inno Setup not found. Install from https://jrsoftware.org/isdl.php
    echo        Portable build: dist\BT-Downloader\
)

REM === Step 5: Create portable zip ===
echo.
echo [5/5] Creating portable zip...
powershell -Command "if (Test-Path 'output\BT-Downloader-Portable-%APP_VERSION%.zip') { Remove-Item 'output\BT-Downloader-Portable-%APP_VERSION%.zip' -Force }"
powershell -Command "Compress-Archive -Path 'dist\BT-Downloader\*' -DestinationPath 'output\BT-Downloader-Portable-%APP_VERSION%.zip' -Force"
if errorlevel 1 (
    echo [WARN] Failed to create zip.
) else (
    echo [OK] Portable zip: output\BT-Downloader-Portable-%APP_VERSION%.zip
)

REM === Step 6: Done ===
echo.
echo ============================================
echo   Build complete!
echo   Portable:  dist\BT-Downloader\
echo   Zip:       output\BT-Downloader-Portable-%APP_VERSION%.zip
if defined ISCC (
    echo   Installer: output\BT-Downloader-Setup-%APP_VERSION%.exe
)
echo ============================================
pause
