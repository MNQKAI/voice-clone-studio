# Project Plan: Local-First Zero-Shot Voice Cloning & TTS Studio

## Architecture Overview
A local-first studio enabling instant zero-shot voice cloning and text-to-speech generation using reference voice memos, modern flow-matching TTS, and an interactive studio UI.

---

## Progress Tracking

### Phase 1: Workspace Setup, Audio Preprocessing & ASR Reference Alignment
- [x] Project scaffold & virtual environment setup
- [x] Central configuration module (`backend/app/config.py`)
  - [x] Auto-provisioned paths (`DATA_DIR`, `VOICES_DIR`, `OUTPUTS_DIR`)
  - [x] Target audio constants (24kHz, 16-bit mono PCM, -18 dBFS target, -40 dBFS silence threshold)
  - [x] Audio reference duration constraints (3.0s - 15.0s)
  - [x] Auto hardware detection (`cuda`, `mps`, `cpu`)
- [x] Audio Preprocessor Service (`backend/app/services/audio_processor.py`)
  - [x] Multi-format ingestion (`.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`)
  - [x] FFmpeg validation & clear error handling
  - [x] 24kHz / 16-bit / mono standardization
  - [x] Silence trimming (< -40 dBFS leading & trailing)
  - [x] Dynamic pause compaction (> 600ms pauses compacted to 150ms natural breath)
  - [x] Windowing & validation (error if < 3.0s, slice to 15.0s with 100ms fade-out)
  - [x] Peak-limited loudness normalization (-18.0 dBFS target, <= 0.0 dBFS peak)
  - [x] Clean export to `reference.wav` with rich metadata
- [x] ASR Reference Transcriber Service (`backend/app/services/transcriber.py`)
  - [x] `faster-whisper` integration (`base.en` default)
  - [x] Automatic device & compute type (`float16` for CUDA, `int8` for CPU/MPS)
  - [x] Clean, punctuated single-string transcription output
- [x] Automated Phase 1 Verification Suite (`backend/tests/test_phase1.py`)
  - [x] Multi-format synthetic test audio generator (`.wav`, `.m4a`)
  - [x] Audio pipeline format & duration assertion verification
  - [x] Whisper transcription pipeline verification

---

### Phase 2: Modular Zero-Shot TTS Inference Engine & Sentence Chunking
- [x] Text Normalization & Sentence Chunker (`backend/app/services/text_chunker.py`)
  - [x] Smart quote replacement & whitespace normalization
  - [x] Abbreviation expansion (`Dr.`, `Mr.`, `Mrs.`, `etc.`, `&`, `vs.`)
  - [x] Boundary-aware sentence and clause segmentation (<= 200 chars target, <= 220 chars hard limit)
  - [x] Terminal punctuation enforcement (`.`, `!`, `?`)
- [x] Audio Stitcher Service (`backend/app/services/tts_engine/audio_stitcher.py`)
  - [x] 30ms linear fade-in and fade-out to eliminate boundary clicks/pops
  - [x] 180ms natural inter-sentence silence gap insertion
  - [x] Multi-chunk concatenation and export as 24kHz 16-bit PCM WAV
- [x] Abstract Base TTS Engine (`backend/app/services/tts_engine/base.py`)
  - [x] Abstract `synthesize_chunk()` interface definition
  - [x] Orchestrated `synthesize()` pipeline: Chunk -> Synthesize -> Stitch -> Master WAV
- [x] Modular Engine Implementations (`backend/app/services/tts_engine/f5_local_engine.py`)
  - [x] `F5TTSEngine`: Local flow-matching engine with lazy-loading and hardware caching
  - [x] `MockTTSEngine`: High-speed deterministic fallback & CI testing adapter
  - [x] `get_tts_engine`: Backend factory with `TTS_BACKEND` environment variable resolution
- [x] Automated Phase 2 Verification Suite (`backend/tests/test_phase2.py`)
  - [x] Text chunker 600+ character paragraph splitting & limit validation
  - [x] Audio stitcher duration, sample rate, and boundary verification
  - [x] End-to-end multi-sentence synthesis and master audio output verification

---

### Phase 3: FastAPI Backend, Voice Profile Persistence & REST Endpoints
- [x] Pydantic Schemas (`backend/app/schemas/models.py`)
  - [x] `VoiceProfile` (id, name, reference_text, duration_sec, created_at, sample_url)
  - [x] `TTSGenerateRequest` (voice_id, text min 1 max 5000 chars, speed 0.5-2.0x)
  - [x] `TTSGenerateResponse` (job_id, voice_id, voice_name, text, audio_url, duration_sec, chunks_count, created_at)
  - [x] `HealthResponse` (status, device, tts_backend, saved_voices_count)
- [x] Voice Profile & History Storage Manager (`backend/app/services/voice_manager.py`)
  - [x] Disk-backed persistence in `backend/data/voices/{voice_id}/` (`reference.wav` + `metadata.json`)
  - [x] `create_voice_profile`: Standardizes audio, runs ASR / custom transcript, saves metadata
  - [x] `list_voices`, `get_voice`, `get_voice_audio_path`, `delete_voice`
  - [x] Disk-backed history index in `backend/data/outputs/history.json`
- [x] REST API Route Handlers (`backend/app/api/`)
  - [x] `POST /api/voices/clone`: Ingests multipart audio, creates voice profile, returns `VoiceProfile`
  - [x] `GET /api/voices`: Returns list of all cloned voice profiles (newest first)
  - [x] `GET /api/voices/{voice_id}/sample`: Streams `reference.wav` audio/wav
  - [x] `DELETE /api/voices/{voice_id}`: Removes voice profile and audio assets
  - [x] `POST /api/tts/generate`: Synthesizes full speech, records history, returns `TTSGenerateResponse`
  - [x] `GET /api/tts/history`: Lists past synthesis jobs
  - [x] `GET /api/tts/audio/{job_id}`: Streams synthesized master WAV audio
- [x] Main FastAPI Application (`backend/app/main.py`)
  - [x] FastAPI initialization with CORS middleware (`allow_origins=["*"]`)
  - [x] Router mounting under `/api/voices` and `/api/tts`
  - [x] `GET /api/health` system device and hardware health endpoint
- [x] Automated Phase 3 API Integration Suite (`backend/tests/test_phase3_api.py`)
  - [x] End-to-end FastAPI `TestClient` verification across all endpoints

---

### Phase 4: React Studio UI & Unified Launch
- [x] Vite + React + Tailwind CSS Studio (`frontend/`)
  - [x] Dark-mode aesthetic (`bg-zinc-950`, `bg-zinc-900`, `border-zinc-800`, emerald/teal accents)
  - [x] Vite development proxy (`/api` -> `http://127.0.0.1:8000`)
- [x] REST API Client Module (`frontend/src/api/client.js`)
  - [x] Health, Voice Cloning, Audio Streaming, and Speech Synthesis functions
- [x] UI Components (`frontend/src/components/`)
  - [x] `Header.jsx`: Title, logo, hardware accelerator badge (`CUDA RTX 3070`), backend status
  - [x] `VoiceCloneModal.jsx`: Voice naming, drag-and-drop memo uploader, live browser microphone recorder with timer, custom transcript override, and loading state
  - [x] `VoiceLibrarySidebar.jsx`: List of cloned voices, duration badge, inline preview audio player, transcript preview, active selector, and delete trigger
  - [x] `TTSWorkbench.jsx`: Active voice banner, script textarea with live char & chunk counts, pace control slider (0.7x-1.3x), generate button with elapsed timer, and featured audio player with download button
  - [x] `GenerationHistory.jsx`: History of previous generations with timestamps, inline player, and download actions
- [x] Unified Launchers
  - [x] Cross-platform launcher: `start.py`
  - [x] Unix launcher: `run_studio.sh`
- [x] Verification Gate:
  - [x] Zero-error production build (`npm run build`)
  - [x] Complete backend test suite passes (13 of 13 tests)
