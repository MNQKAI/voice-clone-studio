@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo =================================================================
echo   Voice Clone Studio - Windows Setup ^& Launcher
echo =================================================================
echo.

:: 1. Check prerequisites
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    echo         Install Python 3.10+ from https://www.python.org/downloads/
    echo         or run: winget install Python.Python.3.12
    pause
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not on PATH.
    echo         Install Node.js 18+ from https://nodejs.org/
    echo         or run: winget install OpenJS.NodeJS.LTS
    pause
    exit /b 1
)

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm is not installed or not on PATH.
    echo         Install Node.js 18+ from https://nodejs.org/
    pause
    exit /b 1
)

where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo [ERROR] FFmpeg is not installed or not on PATH.
    echo         Install FFmpeg via: winget install Gyan.FFmpeg
    echo         Then restart your terminal/Windows and run this script again.
    pause
    exit /b 1
)

:: 2. Create Python virtual environment if missing
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating Python virtual environment ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create Python virtual environment.
        pause
        exit /b 1
    )
)

:: 3. Install Python dependencies if not yet installed
if not exist ".venv\.deps_installed" (
    echo [2/3] Installing Python backend dependencies ^(this may take a few minutes^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 (
        echo [ERROR] Failed to upgrade pip.
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install Python dependencies from backend\requirements.txt.
        pause
        exit /b 1
    )
    echo installed> ".venv\.deps_installed"
)

:: 4. Build frontend if dist/index.html is missing
if not exist "frontend\dist\index.html" (
    echo [3/3] Installing frontend dependencies and building UI...
    pushd frontend
    call npm install
    if errorlevel 1 (
        popd
        echo [ERROR] npm install failed.
        pause
        exit /b 1
    )
    call npm run build
    if errorlevel 1 (
        popd
        echo [ERROR] npm run build failed.
        pause
        exit /b 1
    )
    popd
)

echo.
echo [+] Launching Voice Clone Studio...
".venv\Scripts\python.exe" desktop_app.py
if errorlevel 1 (
    echo.
    echo [ERROR] Voice Clone Studio exited with an error.
    pause
    exit /b 1
)
