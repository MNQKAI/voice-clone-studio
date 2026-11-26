"""Abstract Base Class for Modular Zero-Shot TTS Engines."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, List, Optional
import time
import tempfile
import logging
import soundfile as sf

from app.services.text_chunker import TextChunker
from app.services.tts_engine.audio_stitcher import AudioStitcher
from app.config import OUTPUTS_DIR

logger = logging.getLogger(__name__)


class BaseTTSEngine(ABC):
    """Abstract Base Class defining the zero-shot TTS inference lifecycle."""

    def __init__(
        self,
        text_chunker: Optional[TextChunker] = None,
        audio_stitcher: Optional[AudioStitcher] = None,
    ):
        self.text_chunker = text_chunker or TextChunker()
        self.audio_stitcher = audio_stitcher or AudioStitcher()

    @abstractmethod
    def synthesize_chunk(
        self,
        ref_audio_path: Path,
        ref_text: str,
        target_text: str,
        speed: float = 1.0,
    ) -> Path:
        """Synthesize a single text chunk conditioned on the reference voice.

        Args:
            ref_audio_path: Path to the standardized reference.wav audio file.
            ref_text: Transcript of the reference audio for acoustic token alignment.
            target_text: Text chunk to be synthesized.
            speed: Speech rate multiplier (1.0 = normal).

        Returns:
            Path to the synthesized chunk WAV audio file.
        """
        pass

    def synthesize(
        self,
        ref_audio_path: Path,
        ref_text: str,
        full_text: str,
        output_path: Optional[Path] = None,
        speed: float = 1.0,
    ) -> Dict[str, Any]:
        """Orchestrate text chunking, per-chunk TTS synthesis, and audio stitching.

        Args:
            ref_audio_path: Path to the reference audio file.
            ref_text: Exact transcript of the reference audio.
            full_text: Arbitrary target text to synthesize.
            output_path: Destination path for the master audio WAV. If None, auto-generates in OUTPUTS_DIR.
            speed: Speech rate multiplier (default: 1.0).

        Returns:
            Dictionary with metadata (output_path, chunks, text_chunks, duration_sec, sample_rate).
        """
        ref_audio_path = Path(ref_audio_path).resolve()
        if not ref_audio_path.exists():
            raise FileNotFoundError(f"Reference audio not found: {ref_audio_path}")

        if not ref_text or not ref_text.strip():
            raise ValueError("Reference text cannot be empty. Zero-shot alignment requires reference transcript.")

        if not full_text or not full_text.strip():
            raise ValueError("Target text cannot be empty.")

        t_start = time.perf_counter()

        # 1. Chunk input text into boundary-aware prosody units
        chunks = self.text_chunker.chunk_text(full_text)
        if not chunks:
            raise ValueError("No valid speech text found after sanitization.")

        logger.info("Synthesizing %d text chunks...", len(chunks))

        # 2. Synthesize each chunk
        chunk_audio_paths: List[Path] = []
        t_synth_start = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="tts_chunks_") as temp_dir:
            temp_dir_path = Path(temp_dir)
            for i, chunk in enumerate(chunks):
                logger.debug("Synthesizing chunk %d/%d: '%s'", i + 1, len(chunks), chunk)
                chunk_file = self.synthesize_chunk(
                    ref_audio_path=ref_audio_path,
                    ref_text=ref_text,
                    target_text=chunk,
                    speed=speed,
                )
                chunk_audio_paths.append(chunk_file)
            t_synth_end = time.perf_counter()

            # 3. Stitch chunks into master audio
            if output_path is None:
                import uuid
                output_path = OUTPUTS_DIR / f"synthesis_{uuid.uuid4().hex[:8]}.wav"
            else:
                output_path = Path(output_path).resolve()

            t_stitch_start = time.perf_counter()
            self.audio_stitcher.stitch_to_file(chunk_audio_paths, output_path)
            t_stitch_end = time.perf_counter()

        t_total_end = time.perf_counter()

        synthesis_time_sec = round(t_synth_end - t_synth_start, 3)
        stitch_time_sec = round(t_stitch_end - t_stitch_start, 3)
        generation_time_sec = round(t_total_end - t_start, 3)

        # 4. Gather master output metadata
        info = sf.info(str(output_path))
        metadata = {
            "output_path": str(output_path),
            "chunks": len(chunks),
            "text_chunks": chunks,
            "duration_sec": round(info.duration, 3),
            "sample_rate": info.samplerate,
            "channels": info.channels,
            "file_size_bytes": output_path.stat().st_size,
            "generation_time_sec": generation_time_sec,
            "synthesis_time_sec": synthesis_time_sec,
            "stitch_time_sec": stitch_time_sec,
        }

        logger.info(
            "Synthesis complete: %s (duration: %.2fs, %d chunks, total: %.2fs [synth: %.2fs, stitch: %.2fs])",
            output_path,
            metadata["duration_sec"],
            len(chunks),
            generation_time_sec,
            synthesis_time_sec,
            stitch_time_sec,
        )
        return metadata
