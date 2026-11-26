"""Text-to-Speech (TTS) Generation REST API Endpoints."""

from pathlib import Path
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.schemas.models import TTSGenerateRequest, TTSGenerateResponse
from app.services.voice_manager import VoiceManager
from app.services.tts_engine.f5_local_engine import get_tts_engine
from app.services.tts_engine.base import BaseTTSEngine
from app.config import OUTPUTS_DIR

logger = logging.getLogger(__name__)

router = APIRouter()
_voice_manager: Optional[VoiceManager] = None
_tts_engine: Optional[BaseTTSEngine] = None


def get_voice_manager() -> VoiceManager:
    global _voice_manager
    if _voice_manager is None:
        _voice_manager = VoiceManager()
    return _voice_manager


def get_engine() -> BaseTTSEngine:
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = get_tts_engine()
    return _tts_engine


@router.post(
    "/generate",
    response_model=TTSGenerateResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate zero-shot speech using a cloned voice profile",
)
def generate_speech(request: TTSGenerateRequest):
    """Synthesize speech from input text conditioned on the specified voice profile."""
    manager = get_voice_manager()

    try:
        voice = manager.get_voice(request.voice_id)
        ref_wav_path = manager.get_voice_audio_path(request.voice_id)
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Voice profile '{request.voice_id}' not found.",
        )

    job_id = str(uuid.uuid4())
    output_path = OUTPUTS_DIR / f"{job_id}.wav"
    engine = get_engine()

    try:
        logger.info(
            "Starting synthesis job %s using voice '%s' (speed=%.2f)...",
            job_id,
            voice.name,
            request.speed,
        )
        meta = engine.synthesize(
            ref_audio_path=ref_wav_path,
            ref_text=voice.reference_text,
            full_text=request.text,
            output_path=output_path,
            speed=request.speed,
        )

        response = TTSGenerateResponse(
            job_id=job_id,
            voice_id=voice.id,
            voice_name=voice.name,
            text=request.text,
            audio_url=f"/api/tts/audio/{job_id}",
            duration_sec=meta["duration_sec"],
            chunks_count=meta["chunks"],
            created_at=datetime.now(timezone.utc).isoformat(),
            generation_time_sec=meta.get("generation_time_sec"),
            synthesis_time_sec=meta.get("synthesis_time_sec"),
            stitch_time_sec=meta.get("stitch_time_sec"),
        )

        manager.save_history_entry(response)
        return response

    except ValueError as e:
        logger.warning("Validation error in TTS synthesis: %s", e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error("Synthesis failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Speech synthesis failed: {str(e)}",
        )


@router.get(
    "/history",
    response_model=List[TTSGenerateResponse],
    summary="Retrieve generation history",
)
def get_generation_history():
    """Retrieve history of past TTS generation jobs, newest first."""
    manager = get_voice_manager()
    return manager.get_history()


@router.get(
    "/audio/{job_id}",
    summary="Stream synthesized audio output",
)
def get_synthesized_audio(job_id: str):
    """Stream synthesized output WAV audio by job ID."""
    audio_path = OUTPUTS_DIR / f"{job_id}.wav"
    if not audio_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Synthesized audio for job '{job_id}' not found.",
        )

    return FileResponse(
        path=str(audio_path),
        media_type="audio/wav",
        filename=f"synthesis_{job_id}.wav",
    )
