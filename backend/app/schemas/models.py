"""Pydantic Models and Schemas for Voice Clone Studio."""

from pydantic import BaseModel, Field
from typing import Optional, List


class VoiceProfile(BaseModel):
    """Metadata schema representing a cloned voice profile."""

    id: str = Field(description="Unique UUID identifier for the cloned voice.")
    name: str = Field(description="User-friendly display name of the voice.")
    reference_text: str = Field(description="Punctuated transcript of the reference audio.")
    duration_sec: float = Field(description="Duration in seconds of the reference audio.")
    created_at: str = Field(description="ISO 8601 creation timestamp.")
    sample_url: str = Field(description="URL to stream or download the reference audio sample.")


class VoiceRenameRequest(BaseModel):
    """Payload schema for renaming a voice profile."""

    name: str = Field(
        min_length=1,
        max_length=100,
        description="New display name for the cloned voice profile.",
    )


class TTSGenerateRequest(BaseModel):
    """Payload schema for requesting zero-shot speech synthesis."""

    voice_id: str = Field(description="UUID of the cloned voice profile to use as acoustic reference.")
    text: str = Field(
        min_length=1,
        max_length=5000,
        description="Target text to synthesize into speech (1 to 5000 characters).",
    )
    speed: float = Field(
        default=1.0,
        ge=0.5,
        le=2.0,
        description="Speech synthesis rate multiplier between 0.5x and 2.0x.",
    )


class TTSGenerateResponse(BaseModel):
    """Response schema returned upon successful speech synthesis."""

    job_id: str = Field(description="Unique UUID identifier for the generated synthesis job.")
    voice_id: str = Field(description="ID of the voice profile used.")
    voice_name: str = Field(description="Name of the voice profile used.")
    text: str = Field(description="Target text that was synthesized.")
    audio_url: str = Field(description="API endpoint URL to stream or download the output audio.")
    duration_sec: float = Field(description="Total duration in seconds of the master synthesized audio.")
    chunks_count: int = Field(description="Number of prosodic sentence chunks synthesized and stitched.")
    created_at: str = Field(description="ISO 8601 generation timestamp.")
    generation_time_sec: Optional[float] = Field(
        default=None,
        description="Total elapsed time in seconds to generate the speech.",
    )
    synthesis_time_sec: Optional[float] = Field(
        default=None,
        description="Time in seconds spent in neural model synthesis.",
    )
    stitch_time_sec: Optional[float] = Field(
        default=None,
        description="Time in seconds spent crossfading and stitching audio chunks.",
    )


class HealthResponse(BaseModel):
    """Response schema for system health and hardware status."""

    status: str = Field(default="ok")
    device: str = Field(description="Active hardware compute device (cuda, mps, cpu).")
    tts_backend: str = Field(description="Configured TTS engine backend (f5, mock).")
    saved_voices_count: int = Field(description="Count of active cloned voice profiles.")
