"""Voice Profile & Synthesis History Management Service.

Handles disk-backed persistence for cloned voice references and synthesis histories:
- Voice directory: backend/data/voices/{voice_id}/ (reference.wav + metadata.json)
- Output history index: backend/data/outputs/history.json
"""

from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
import json
import uuid
import shutil
import logging

from app.config import VOICES_DIR, OUTPUTS_DIR
from app.schemas.models import VoiceProfile, TTSGenerateResponse
from app.services.audio_processor import AudioProcessor
from app.services.transcriber import ReferenceTranscriber

logger = logging.getLogger(__name__)


class VoiceManager:
    """Manages creation, retrieval, and lifecycle of cloned voice profiles and TTS history."""

    def __init__(
        self,
        voices_dir: Path = VOICES_DIR,
        outputs_dir: Path = OUTPUTS_DIR,
        audio_processor: Optional[AudioProcessor] = None,
        transcriber: Optional[ReferenceTranscriber] = None,
    ):
        self.voices_dir = Path(voices_dir).resolve()
        self.outputs_dir = Path(outputs_dir).resolve()
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self._audio_processor = audio_processor
        self._transcriber = transcriber
        self.history_file = self.outputs_dir / "history.json"

    @property
    def audio_processor(self) -> AudioProcessor:
        if self._audio_processor is None:
            self._audio_processor = AudioProcessor()
        return self._audio_processor

    @property
    def transcriber(self) -> ReferenceTranscriber:
        if self._transcriber is None:
            self._transcriber = ReferenceTranscriber()
        return self._transcriber

    def create_voice_profile(
        self,
        upload_file_path: Path,
        name: str,
        custom_transcript: Optional[str] = None,
    ) -> VoiceProfile:
        """Create a new persistent cloned voice profile from a voice memo.

        Args:
            upload_file_path: Path to raw input audio file (.m4a, .mp3, .wav, etc.).
            name: User-assigned name for the voice.
            custom_transcript: Optional user-provided reference transcript override.

        Returns:
            Created VoiceProfile instance.
        """
        voice_id = str(uuid.uuid4())
        voice_dir = self.voices_dir / voice_id
        voice_dir.mkdir(parents=True, exist_ok=True)

        ref_wav_path = voice_dir / "reference.wav"

        # 1. Process and standardize audio to 24kHz 16-bit mono PCM
        audio_meta = self.audio_processor.process_voice_memo(
            input_path=upload_file_path,
            output_path=ref_wav_path,
        )

        # 2. Derive reference transcript (strictly aligned with the exported reference audio)
        if custom_transcript and custom_transcript.strip() and not audio_meta.get("was_sliced", False):
            ref_text = custom_transcript.strip()
            logger.info("Using user-supplied transcript for voice '%s': '%s'", name, ref_text)
        else:
            if audio_meta.get("was_sliced", False):
                logger.info(
                    "Voice memo for '%s' was trimmed to %.2fs window; re-transcribing with Whisper for strict acoustic alignment...",
                    name,
                    audio_meta["duration_sec"],
                )
            else:
                logger.info("Transcribing reference audio for voice '%s' using faster-whisper...", name)
            ref_text = self.transcriber.transcribe(ref_wav_path)

        # 3. Create metadata and persist
        profile = VoiceProfile(
            id=voice_id,
            name=name.strip(),
            reference_text=ref_text,
            duration_sec=audio_meta["duration_sec"],
            created_at=datetime.now(timezone.utc).isoformat(),
            sample_url=f"/api/voices/{voice_id}/sample",
        )

        meta_path = voice_dir / "metadata.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(profile.model_dump(), f, indent=2, ensure_ascii=False)

        logger.info("Created voice profile %s ('%s', %.2fs)", voice_id, profile.name, profile.duration_sec)
        return profile

    def list_voices(self) -> List[VoiceProfile]:
        """List all available cloned voice profiles, newest first."""
        voices: List[VoiceProfile] = []

        if not self.voices_dir.exists():
            return voices

        for folder in self.voices_dir.iterdir():
            if folder.is_dir():
                meta_path = folder / "metadata.json"
                if meta_path.is_file():
                    try:
                        with open(meta_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            voices.append(VoiceProfile(**data))
                    except Exception as e:
                        logger.warning("Failed to load metadata in %s: %s", folder, e)

        # Sort newest first
        voices.sort(key=lambda v: v.created_at, reverse=True)
        return voices

    def get_voice(self, voice_id: str) -> VoiceProfile:
        """Retrieve a specific voice profile by ID, or raise FileNotFoundError."""
        meta_path = self.voices_dir / voice_id / "metadata.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"Voice profile '{voice_id}' not found.")

        with open(meta_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return VoiceProfile(**data)

    def get_voice_audio_path(self, voice_id: str) -> Path:
        """Get the absolute path to a voice's reference.wav."""
        wav_path = self.voices_dir / voice_id / "reference.wav"
        if not wav_path.is_file():
            raise FileNotFoundError(f"Reference audio for voice '{voice_id}' not found.")
        return wav_path

    def rename_voice(self, voice_id: str, new_name: str) -> VoiceProfile:
        """Rename an existing voice profile and update its persisted metadata.json."""
        cleaned_name = new_name.strip()
        if not cleaned_name:
            raise ValueError("Voice name cannot be empty.")

        meta_path = self.voices_dir / voice_id / "metadata.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"Voice profile '{voice_id}' not found.")

        with open(meta_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        data["name"] = cleaned_name
        profile = VoiceProfile(**data)

        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(profile.model_dump(), f, indent=2, ensure_ascii=False)

        # Update historical records in history.json so they reflect the new name
        if self.history_file.is_file():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    records = json.load(f)
                updated = False
                for r in records:
                    if r.get("voice_id") == voice_id:
                        r["voice_name"] = cleaned_name
                        updated = True
                if updated:
                    with open(self.history_file, "w", encoding="utf-8") as f:
                        json.dump(records, f, indent=2, ensure_ascii=False)
            except Exception as e:
                logger.warning("Failed updating voice name in history.json: %s", e)

        logger.info("Renamed voice profile %s to '%s'", voice_id, cleaned_name)
        return profile

    def delete_voice(self, voice_id: str) -> bool:
        """Delete a voice profile and its associated audio files."""
        voice_dir = self.voices_dir / voice_id
        if voice_dir.is_dir():
            shutil.rmtree(voice_dir, ignore_errors=True)
            logger.info("Deleted voice profile: %s", voice_id)
            return True
        return False

    def save_history_entry(self, entry: TTSGenerateResponse) -> None:
        """Append a synthesis job record to outputs/history.json."""
        records: List[Dict[str, Any]] = []

        if self.history_file.is_file():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    records = json.load(f)
            except Exception as e:
                logger.warning("Error reading history.json (%s), creating fresh history.", e)
                records = []

        records.insert(0, entry.model_dump())

        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)

    def get_history(self) -> List[TTSGenerateResponse]:
        """Retrieve synthesis history, newest first."""
        if not self.history_file.is_file():
            return []

        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                records = json.load(f)
                return [TTSGenerateResponse(**r) for r in records]
        except Exception as e:
            logger.warning("Failed parsing history.json: %s", e)
            return []
