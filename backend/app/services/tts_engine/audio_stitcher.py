"""Audio Stitcher Service.

Concatenates multiple synthesized audio segments into a seamless master track:
- Applies 30ms linear fade-in and fade-out to each chunk to eliminate boundary pop/click artifacts.
- Inserts a natural 180ms inter-sentence silence gap between consecutive chunks.
- Exports the stitched master recording as 24kHz 16-bit PCM WAV.
"""

from pathlib import Path
from typing import List, Union
import logging
import numpy as np
import soundfile as sf

from app.config import TARGET_SAMPLE_RATE

logger = logging.getLogger(__name__)


class AudioStitcher:
    """Stitches audio segments with boundary crossfading and inter-sentence pauses."""

    def __init__(
        self,
        sample_rate: int = TARGET_SAMPLE_RATE,
        silence_gap_ms: int = 240,
        fade_ms: int = 30,
    ):
        self.sample_rate = sample_rate
        self.silence_gap_ms = silence_gap_ms
        self.fade_ms = fade_ms

        self.silence_gap_samples = int((self.silence_gap_ms / 1000.0) * self.sample_rate)
        self.fade_samples = int((self.fade_ms / 1000.0) * self.sample_rate)

    def _apply_linear_fade(self, audio: np.ndarray) -> np.ndarray:
        """Apply linear fade-in and fade-out to avoid click/pop artifacts."""
        if len(audio) == 0:
            return audio

        fade_len = min(self.fade_samples, len(audio) // 2)
        if fade_len <= 0:
            return audio

        audio = audio.copy()
        fade_in = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
        fade_out = np.linspace(1.0, 0.0, fade_len, dtype=np.float32)

        audio[:fade_len] *= fade_in
        audio[-fade_len:] *= fade_out
        return audio

    def _load_segment(self, segment: Union[np.ndarray, Path, str]) -> np.ndarray:
        """Convert input segment (Path, str, or ndarray) to 1D float32 audio."""
        if isinstance(segment, (str, Path)):
            path = Path(segment).resolve()
            if not path.exists():
                raise FileNotFoundError(f"Audio segment not found: {path}")
            data, sr = sf.read(str(path), dtype="float32")
            if sr != self.sample_rate:
                logger.warning(
                    "Segment sample rate %d differs from target %d. Resampling may be required.",
                    sr,
                    self.sample_rate,
                )
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            return data.astype(np.float32)

        elif isinstance(segment, np.ndarray):
            data = segment
            if data.ndim > 1:
                data = np.mean(data, axis=1)

            if np.issubdtype(data.dtype, np.integer):
                # Convert int16 to float32 (-1.0 to 1.0)
                data = data.astype(np.float32) / 32768.0
            else:
                data = data.astype(np.float32)

            return data

        else:
            raise TypeError(f"Unsupported audio segment type: {type(segment)}")

    def stitch(self, segments: List[Union[np.ndarray, Path, str]]) -> np.ndarray:
        """Stitch multiple audio chunks into a single concatenated float32 array."""
        if not segments:
            return np.zeros(0, dtype=np.float32)

        silence = np.zeros(self.silence_gap_samples, dtype=np.float32)
        assembled_chunks: List[np.ndarray] = []

        for i, raw_seg in enumerate(segments):
            chunk = self._load_segment(raw_seg)
            chunk = self._apply_linear_fade(chunk)
            assembled_chunks.append(chunk)

            # Insert silence gap between consecutive chunks
            if i < len(segments) - 1:
                assembled_chunks.append(silence)

        stitched = np.concatenate(assembled_chunks)

        # Peak limiting: prevent clipping above 1.0
        peak = np.max(np.abs(stitched)) if len(stitched) > 0 else 0.0
        if peak > 1.0:
            stitched = stitched / peak

        return stitched

    def stitch_to_file(
        self,
        segments: List[Union[np.ndarray, Path, str]],
        output_path: Union[str, Path],
    ) -> Path:
        """Stitch audio chunks and export as a 24kHz 16-bit PCM WAV file."""
        output_path = Path(output_path).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        stitched_float = self.stitch(segments)

        # Convert float32 [-1.0, 1.0] to int16 PCM [-32768, 32767]
        pcm_16 = (np.clip(stitched_float, -1.0, 1.0) * 32767.0).astype(np.int16)

        sf.write(str(output_path), pcm_16, self.sample_rate, subtype="PCM_16")
        logger.info(
            "Stitched %d segments into %s (duration: %.2fs)",
            len(segments),
            output_path,
            len(pcm_16) / self.sample_rate,
        )
        return output_path
