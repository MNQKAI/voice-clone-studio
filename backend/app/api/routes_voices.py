"""Voice Management & Cloning REST API Endpoints."""

from pathlib import Path
from typing import List, Optional
import tempfile
import logging
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from fastapi.responses import FileResponse

from app.schemas.models import VoiceProfile, VoiceRenameRequest
from app.services.voice_manager import VoiceManager
from app.services.audio_processor import SUPPORTED_FORMATS

logger = logging.getLogger(__name__)

router = APIRouter()
_voice_manager: Optional[VoiceManager] = None


def get_voice_manager() -> VoiceManager:
    global _voice_manager
    if _voice_manager is None:
        _voice_manager = VoiceManager()
    return _voice_manager


@router.post(
    "/clone",
    response_model=VoiceProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Clone a voice from an uploaded voice recording",
)
async def clone_voice(
    file: UploadFile = File(..., description="Audio recording (.m4a, .mp3, .wav, .flac, .ogg)"),
    name: str = Form(..., description="Display name for the cloned voice profile"),
    transcript: Optional[str] = Form(None, description="Optional manual transcript override for acoustic alignment"),
):
    """Ingest, standardize, trim, align transcript, and persist a new voice profile."""
    filename = file.filename or "upload.wav"
    ext = Path(filename).suffix.lower()

    if ext not in SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_FORMATS))}",
        )

    # Save incoming upload to temporary file
    temp_upload = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            temp_path = Path(tf.name)
            content = await file.read()
            tf.write(content)

        manager = get_voice_manager()
        profile = manager.create_voice_profile(
            upload_file_path=temp_path,
            name=name,
            custom_transcript=transcript,
        )
        return profile

    except ValueError as e:
        logger.warning("Audio processing error during voice clone: %s", e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error("Unexpected error cloning voice: %s", e, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink(missing_ok=True)


@router.get(
    "",
    response_model=List[VoiceProfile],
    summary="List all available cloned voice profiles",
)
def list_voices():
    """Retrieve all persisted voice profiles, newest first."""
    manager = get_voice_manager()
    return manager.list_voices()


@router.get(
    "/{voice_id}/sample",
    summary="Stream reference audio sample for a voice",
)
def get_voice_sample(voice_id: str):
    """Stream reference.wav audio sample for browser playback."""
    manager = get_voice_manager()
    try:
        audio_path = manager.get_voice_audio_path(voice_id)
        return FileResponse(
            path=str(audio_path),
            media_type="audio/wav",
            filename=f"voice_{voice_id}_reference.wav",
        )
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Voice profile '{voice_id}' not found.",
        )


@router.patch(
    "/{voice_id}",
    response_model=VoiceProfile,
    summary="Rename an existing voice profile",
)
@router.put(
    "/{voice_id}",
    response_model=VoiceProfile,
    summary="Rename an existing voice profile (PUT alias)",
)
def rename_voice(voice_id: str, payload: VoiceRenameRequest):
    """Update the display name of a cloned voice profile."""
    manager = get_voice_manager()
    try:
        profile = manager.rename_voice(voice_id, payload.name)
        return profile
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Voice profile '{voice_id}' not found.",
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.delete(
    "/{voice_id}",
    summary="Delete a cloned voice profile",
)
def delete_voice(voice_id: str):
    """Delete a voice profile and its associated audio files."""
    manager = get_voice_manager()
    success = manager.delete_voice(voice_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Voice profile '{voice_id}' not found.",
        )
    return {"status": "deleted", "voice_id": voice_id}
