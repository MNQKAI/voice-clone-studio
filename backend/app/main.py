"""Voice Clone Studio FastAPI Application Entrypoint."""

import os
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import detect_hardware
from app.schemas.models import HealthResponse
from app.services.voice_manager import VoiceManager
from app.services.tts_engine.f5_local_engine import is_f5_available
from app.api.routes_voices import router as voices_router
from app.api.routes_tts import router as tts_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("voice_clone_studio")

app = FastAPI(
    title="Zero-Shot Voice Cloning & TTS Studio API",
    description="Local-first zero-shot voice cloning and text-to-speech studio backend.",
    version="1.0.0",
)

# CORS configuration for local React development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routers
app.include_router(voices_router, prefix="/api/voices", tags=["Voices"])
app.include_router(tts_router, prefix="/api/tts", tags=["TTS"])


@app.get(
    "/api/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="System and hardware health check",
)
def health_check():
    """Return hardware compute capability, configured TTS backend, and voice counts."""
    manager = VoiceManager()
    voices = manager.list_voices()
    configured = os.environ.get("TTS_BACKEND", "").lower().strip()

    if configured == "mock":
        active_backend = "mock"
    elif is_f5_available():
        active_backend = "f5-tts"
    else:
        active_backend = "mock (fallback)"

    return HealthResponse(
        status="ok",
        device=detect_hardware(),
        tts_backend=active_backend,
        saved_voices_count=len(voices),
    )


# Mount static production UI build if available
_dist_dir = (Path(__file__).resolve().parent.parent.parent / "frontend" / "dist").resolve()
if _dist_dir.exists() and (_dist_dir / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(_dist_dir), html=True), name="frontend")
    logger.info("Mounted production frontend from: %s", _dist_dir)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
