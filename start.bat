@echo off
chcp 65001 >nul 2>&1
echo ============================================
echo   BT Downloader - Windows Launcher
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.11+: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Python found.

REM Create venv if not exists
if not exist "backend\venv\Scripts\activate.bat" (
    echo [INFO] Creating virtual environment...
    python -m venv backend\venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

REM Activate venv and install deps
call backend\venv\Scripts\activate.bat
pip install -r backend\requirements.txt -q
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)
echo [OK] Dependencies installed.

REM Copy OpenSSL 1.1 DLLs for libtorrent (pyd requires 1.1, not 3.x)
if not exist "backend\venv\Lib\site-packages\libtorrent\libcrypto-1_1-x64.dll" (
    echo [INFO] libtorrent requires OpenSSL 1.1 DLLs. Searching...
    set "SSL_FOUND=0"
    for %%P in (
        "D:\Program Files\Anaconda3\Library\bin"
        "C:\Program Files\Anaconda3\Library\bin"
        "C:\Anaconda3\Library\bin"
        "%USERPROFILE%\.conda\envs\*\Library\bin"
    ) do (
        if exist "%%P\libcrypto-1_1-x64.dll" (
            copy /Y "%%P\libcrypto-1_1-x64.dll" "backend\venv\Lib\site-packages\libtorrent\" >nul 2>&1
            copy /Y "%%P\libssl-1_1-x64.dll" "backend\venv\Lib\site-packages\libtorrent\" >nul 2>&1
            echo [OK] OpenSSL 1.1 DLLs copied from %%P
            set "SSL_FOUND=1"
            goto :dll_done
        )
    )
    if "%SSL_FOUND%"=="0" (
        echo [INFO] OpenSSL 1.1 not found locally. Installing via conda...
        where conda >nul 2>&1
        if not errorlevel 1 (
            conda create -n _bt_tmp openssl=1.1.1 -y >nul 2>&1
            for /F "tokens=*" %%E in ('conda info --envs ^| findstr _bt_tmp') do (
                for %%D in ("%%E\..\Library\bin\libcrypto-1_1-x64.dll") do (
                    if exist "%%~D" (
                        copy /Y "%%~D" "backend\venv\Lib\site-packages\libtorrent\" >nul 2>&1
                        copy /Y "%%~pDlibssl-1_1-x64.dll" "backend\venv\Lib\site-packages\libtorrent\" >nul 2>&1
                        echo [OK] OpenSSL 1.1 DLLs installed via conda
                        set "SSL_FOUND=1"
                    )
                )
            )
            conda env remove -n _bt_tmp -y >nul 2>&1
        )
    )
    if "%SSL_FOUND%"=="0" (
        echo [ERROR] libtorrent requires OpenSSL 1.1 DLLs (libcrypto-1_1-x64.dll, libssl-1_1-x64.dll)
        echo         Install Anaconda or download OpenSSL 1.1 from https://slproweb.com/products/Win32OpenSSL.html
        echo         Then copy the DLLs to: backend\venv\Lib\site-packages\libtorrent\
        pause
        exit /b 1
    )
    :dll_done
)

REM Build frontend if dist doesn't exist
if not exist "frontend\dist\index.html" (
    echo [INFO] Building frontend...
    where npm >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] npm not found. Install Node.js 20+: https://nodejs.org/
        pause
        exit /b 1
    )
    cd frontend
    call npm install
    call npm run build
    cd ..
    if not exist "frontend\dist\index.html" (
        echo [ERROR] Frontend build failed.
        pause
        exit /b 1
    )
)
echo [OK] Frontend ready.

REM Start backend
echo.
echo Starting BT Downloader on http://localhost:8088
echo Press Ctrl+C to stop.
echo.
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8088
if errorlevel 1 (
    echo.
    echo [ERROR] Server exited with an error.
    pause
)
