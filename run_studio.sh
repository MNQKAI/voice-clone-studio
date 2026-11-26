#!/usr/bin/env bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "Checking FFmpeg and Node.js..."
command -v ffmpeg >/dev/null 2>&1 || { echo >&2 "Error: FFmpeg is required but not installed."; exit 1; }
command -v npm >/dev/null 2>&1 || { echo >&2 "Error: npm is required but not installed."; exit 1; }

PYTHON_BIN="python3"
if [ -f ".venv/bin/python" ]; then
    PYTHON_BIN=".venv/bin/python"
elif [ -f ".venv/Scripts/python.exe" ]; then
    PYTHON_BIN=".venv/Scripts/python.exe"
fi

echo "Starting Voice Clone Studio..."
exec "$PYTHON_BIN" start.py
