"""FastAPI API Routers."""

from app.api.routes_voices import router as voices_router
from app.api.routes_tts import router as tts_router

__all__ = ["voices_router", "tts_router"]
