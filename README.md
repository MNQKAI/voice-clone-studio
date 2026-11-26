# Voice Clone Studio

A local-first zero-shot voice cloning and text-to-speech (TTS) studio powered by FastAPI, F5-TTS, `faster-whisper`, React + Vite + Tailwind CSS, and an optional native desktop window (`pywebview`).

## Key Features

- **Audio Preprocessing:** Multi-format ingestion (`.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`) standardized to 24 kHz 16-bit mono PCM with silence trimming and loudness normalization.
- **Automatic Reference Transcription:** Uses `faster-whisper` (`base.en` default) to transcribe reference voice memos, with support for custom transcript overrides.
- **Zero-Shot TTS & Audio Stitching:** Sentence/clause chunking and click-free audio stitching via F5-TTS.
- **Local Voice & History Management:** Persistent local storage for cloned voice profiles and generated audio history.
- **Web & Desktop Modes:** Run as a local web studio (`start.py` / `run_studio.sh`) or as a standalone native desktop app (`desktop_app.py`).

## Prerequisites

- **Python** 3.10+
- **Node.js** 18+
- **FFmpeg** installed and available on `PATH`
- **Optional:** CUDA-capable NVIDIA GPU (automatically falls back to MPS or CPU)

> **Note:** F5-TTS and Whisper model weights are downloaded automatically from Hugging Face on first run.

## Quick Start (Windows)

1. Download `VoiceCloneStudio-v1.0.0-Windows.zip` from [Releases](https://github.com/MNQKAI/voice-clone-studio/releases).
2. Unzip it and double-click `setup_and_run.bat`.
   - The first run installs Python/Node dependencies and builds the UI.
   - Subsequent runs launch the desktop app immediately.

## Setup

1. **Create and activate a Python virtual environment:**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. **Install backend dependencies:**
   ```bash
   pip install -r backend/requirements.txt
   ```

3. **Install frontend dependencies:**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

## Running the App

### Web Studio (Dev Mode)
```bash
python start.py
```
Or on Unix/macOS:
```bash
./run_studio.sh
```
- **Web Studio:** `http://localhost:5173`
- **API Docs:** `http://127.0.0.1:8000/docs`

### Native Desktop App
```bash
python desktop_app.py
```
Builds `frontend/dist` automatically if missing. On Windows, you can also create Desktop and Start Menu shortcuts with:
```bash
python desktop_app.py --setup-shortcuts
```

## Running Tests

```bash
# From the repository root (with PYTHONPATH=backend)
PYTHONPATH=backend pytest backend/tests
```
Or on Windows PowerShell:
```powershell
$env:PYTHONPATH="backend"; pytest backend/tests
```

## Responsible Use & Licensing

- **Responsible Use:** Only clone voices that you own or have explicit permission to use.
- **Licensing:** Upstream model weights (F5-TTS, Whisper) are downloaded at runtime and remain subject to their respective licenses.
