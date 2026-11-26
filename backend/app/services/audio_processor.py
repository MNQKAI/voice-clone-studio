"""Audio Preprocessing Service for Voice Clone Studio.

Standardizes voice memos (.m4a, .mp3, .wav, .flac, .ogg) to 24000 Hz, 16-bit mono PCM WAV,
trims silence, compacts pauses, enforces reference duration windows (3.0s - 15.0s),
and normalizes loudness with peak limiting.
"""

from pathlib import Path
from typing import Dict, Any, Optional, Union
import shutil
import logging
import numpy as np
import soundfile as sf
from pydub import AudioSegment
from pydub.silence import detect_leading_silence, split_on_silence

from app.config import (
    TARGET_SAMPLE_RATE,
    TARGET_CHANNELS,
    TARGET_SAMPLE_WIDTH,
    TARGET_DBFS,
    SILENCE_THRESH_DBFS,
    MIN_REF_DURATION_SEC,
    MAX_REF_DURATION_SEC,
    VOICES_DIR,
)

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {".m4a", ".mp3", ".wav", ".flac", ".ogg"}


class AudioProcessor:
    """Preprocesses and normalizes audio files for zero-shot TTS reference conditioning."""

    def __init__(
        self,
        sample_rate: int = TARGET_SAMPLE_RATE,
        channels: int = TARGET_CHANNELS,
        sample_width: int = TARGET_SAMPLE_WIDTH,
        target_dbfs: float = TARGET_DBFS,
        silence_thresh_dbfs: float = SILENCE_THRESH_DBFS,
        min_duration_sec: float = MIN_REF_DURATION_SEC,
        max_duration_sec: float = MAX_REF_DURATION_SEC,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.sample_width = sample_width
        self.target_dbfs = target_dbfs
        self.silence_thresh_dbfs = silence_thresh_dbfs
        self.min_duration_sec = min_duration_sec
        self.max_duration_sec = max_duration_sec

        self._verify_ffmpeg()

    @staticmethod
    def _verify_ffmpeg() -> str:
        """Verify that ffmpeg is available on the system PATH."""
        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            raise RuntimeError(
                "FFmpeg is not installed or not found on the system PATH. "
                "FFmpeg is required to ingest multi-format voice recordings "
                "(.m4a, .mp3, .wav, .flac, .ogg)."
            )
        return ffmpeg_path

    def _denoise_audio(self, sound: AudioSegment, prop_decrease: float = 0.75) -> AudioSegment:
        """Apply spectral gating noise reduction to eliminate pre-amp hiss, fan noise, and ambient hum."""
        try:
            import noisereduce as nr

            samples = np.array(sound.get_array_of_samples(), dtype=np.float32) / 32768.0
            if len(samples) == 0:
                return sound

            denoised = nr.reduce_noise(
                y=samples,
                sr=self.sample_rate,
                stationary=True,
                prop_decrease=prop_decrease,
            )
            denoised_int16 = (np.clip(denoised, -1.0, 1.0) * 32767.0).astype(np.int16)
            return sound._spawn(denoised_int16.tobytes())
        except Exception as exc:
            logger.warning("Noise reduction pass notice: %s", exc)
            return sound

    def _strip_silence(self, sound: AudioSegment) -> AudioSegment:
        """Strip leading and trailing silence below silence_thresh_dbfs."""
        start_trim = detect_leading_silence(
            sound, silence_threshold=self.silence_thresh_dbfs, chunk_size=10
        )
        end_trim = detect_leading_silence(
            sound.reverse(), silence_threshold=self.silence_thresh_dbfs, chunk_size=10
        )

        duration_ms = len(sound)
        if start_trim >= duration_ms:
            raise ValueError(
                f"Audio contains only silence (amplitude below {self.silence_thresh_dbfs} dBFS)."
            )

        end_index = duration_ms - end_trim
        if end_index <= start_trim:
            raise ValueError(
                f"Audio contains only silence after trimming (amplitude below {self.silence_thresh_dbfs} dBFS)."
            )

        return sound[start_trim:end_index]

    def _compact_pauses(
        self,
        sound: AudioSegment,
        max_pause_ms: int = 600,
        target_pause_ms: int = 250,
    ) -> AudioSegment:
        """Split internal pauses longer than max_pause_ms and compact them to target_pause_ms."""
        keep_each = target_pause_ms // 2
        chunks = split_on_silence(
            sound,
            min_silence_len=max_pause_ms,
            silence_thresh=self.silence_thresh_dbfs,
            keep_silence=keep_each,
        )

        if not chunks:
            return sound

        compacted = chunks[0]
        for chunk in chunks[1:]:
            compacted += chunk

        return compacted

    def _normalize_loudness(self, sound: AudioSegment) -> AudioSegment:
        """Normalize amplitude to target_dbfs with peak limiting so waveform never clips."""
        if sound.dBFS != float("-inf"):
            gain = self.target_dbfs - sound.dBFS
            sound = sound.apply_gain(gain)

        # Peak limiting: if max peak is above 0.0 dBFS, apply attenuation
        if sound.max_dBFS > 0.0:
            sound = sound.apply_gain(-sound.max_dBFS)

        return sound

    def process_voice_memo(
        self,
        input_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        """Ingest, standardize, trim, compact pauses, window, and normalize a voice memo.

        Args:
            input_path: Path to the input voice memo (.m4a, .mp3, .wav, .flac, .ogg).
            output_path: Path for the exported reference.wav. If None, exports to VOICES_DIR.

        Returns:
            Dictionary with metadata (duration_sec, sample_rate, channels, original_filename, output_path).
        """
        input_path = Path(input_path).resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Audio file does not exist: {input_path}")

        ext = input_path.suffix.lower()
        if ext not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported audio format '{ext}'. "
                f"Supported formats: {', '.join(sorted(SUPPORTED_FORMATS))}"
            )

        # 1. Ingestion
        logger.info("Ingesting audio file: %s", input_path)
        audio = AudioSegment.from_file(str(input_path))

        # 2. Standardization: 24kHz, 16-bit, mono PCM
        audio = audio.set_frame_rate(self.sample_rate)
        audio = audio.set_channels(self.channels)
        audio = audio.set_sample_width(self.sample_width)

        # 3. Spectral Denoising (remove microphone static, fan noise, and ambient hum)
        audio = self._denoise_audio(audio)

        # 4. Silence Trimming & Pause Compaction
        audio = self._strip_silence(audio)
        audio = self._compact_pauses(audio)

        # 4. Duration Windowing (min 3.0s, max 15.0s)
        min_ms = int(self.min_duration_sec * 1000)
        max_ms = int(self.max_duration_sec * 1000)

        if len(audio) < min_ms:
            raise ValueError(
                f"Cleaned audio duration ({len(audio)/1000.0:.2f}s) is shorter than the "
                f"minimum required reference duration ({self.min_duration_sec:.1f}s). "
                f"Please provide an audio sample with at least {self.min_duration_sec:.1f}s of active speech."
            )

        was_sliced = False
        if len(audio) > max_ms:
            # Slice first max_duration_sec with 100ms fade-out to prevent pop/click artifacts
            audio = audio[:max_ms].fade_out(100)
            was_sliced = True

        # 5. Loudness Normalization (-18 dBFS with peak limiting <= 0.0 dBFS)
        audio = self._normalize_loudness(audio)

        # Convert to numpy int16 array with boundary protection
        samples = np.array(audio.get_array_of_samples(), dtype=np.int16)
        samples = np.clip(samples, -32768, 32767)

        # 6. Output Export
        if output_path is None:
            voice_dir = VOICES_DIR / input_path.stem
            voice_dir.mkdir(parents=True, exist_ok=True)
            output_path = voice_dir / "reference.wav"
        else:
            output_path = Path(output_path).resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)

        sf.write(str(output_path), samples, self.sample_rate, subtype="PCM_16")

        metadata = {
            "duration_sec": round(len(samples) / self.sample_rate, 3),
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "sample_width": self.sample_width,
            "original_filename": input_path.name,
            "output_path": str(output_path),
            "file_size_bytes": output_path.stat().st_size,
            "was_sliced": was_sliced,
        }

        logger.info("Processed voice memo saved to %s (duration: %.2fs)", output_path, metadata["duration_sec"])
        return metadata
