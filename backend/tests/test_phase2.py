"""Phase 2 Verification Test Suite.

Verifies:
1. TextChunker: Text sanitization, abbreviation expansion, sentence & clause boundary chunking (<= 220 chars).
2. AudioStitcher: Boundary fade-in/fade-out, inter-sentence 180ms silence gap, 24kHz 16-bit PCM WAV export.
3. End-to-End BaseTTSEngine / MockTTSEngine: Multi-sentence synthesis pipeline exporting to backend/data/outputs/.
4. TTS Engine Factory and configuration adapters.
"""

import sys
import shutil
import tempfile
from pathlib import Path
import pytest
import soundfile as sf
import numpy as np

# Ensure backend package is in python search path
TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import (
    TARGET_SAMPLE_RATE,
    TARGET_CHANNELS,
    OUTPUTS_DIR,
)
from app.services.text_chunker import TextChunker
from app.services.tts_engine.audio_stitcher import AudioStitcher
from app.services.tts_engine.base import BaseTTSEngine
from app.services.tts_engine.f5_local_engine import (
    F5TTSEngine,
    MockTTSEngine,
    get_tts_engine,
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test artifacts and auto-cleanup."""
    d = Path(tempfile.mkdtemp(prefix="voice_studio_phase2_"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


class TestTextChunker:
    """TextChunker sanitization and prosodic sentence chunking verification."""

    def test_text_sanitization(self):
        """Verify smart quotes, typographical symbols, and abbreviations are normalized."""
        chunker = TextChunker()
        raw = "“Hello Dr. Watson,” said Mr. Holmes & Prof. Moriarty vs. the world... It’s fine."
        sanitized = chunker.sanitize(raw)

        # Smart quotes cleaned
        assert '"Hello' in sanitized
        assert "Doctor Watson" in sanitized
        assert "Mister Holmes" in sanitized
        assert "Professor Moriarty" in sanitized
        assert "versus" in sanitized
        assert "and" in sanitized
        assert "It's fine" in sanitized

    def test_multi_sentence_paragraph_chunking(self):
        """Pass a 600+ character paragraph and assert all chunks are <= 220 chars."""
        chunker = TextChunker(max_chars=200, hard_limit=220)

        # 600+ character paragraph containing short sentences, abbreviations, and long clauses
        paragraph = (
            "“Welcome to the speech studio,” said Dr. Watson as he carefully adjusted the microphone for the recording session. "
            "The neural network requires clean, well-aligned reference voice samples to generate natural and expressive human speech. "
            "However, long continuous paragraphs must be divided into smaller prosodic units — otherwise, the flow-matching "
            "diffusion process may accelerate, hallucinate words, or drop phonetic clarity when processing long input sequences. "
            "By segmenting the input text at natural sentence and clause boundaries, the studio ensures stable synthesis & high acoustic fidelity. "
            "This architecture guarantees that even very complex books and articles can be voiced effortlessly. "
            "Are you ready to begin the demonstration?"
        )

        assert len(paragraph) >= 600

        chunks = chunker.chunk_text(paragraph)

        # Assert multiple chunks generated
        assert len(chunks) >= 3

        for i, chunk in enumerate(chunks):
            # Assert hard limit strictly respected
            assert len(chunk) <= 220, f"Chunk {i} exceeded 220 chars: {len(chunk)} ('{chunk}')"
            # Assert terminal punctuation enforced
            assert chunk[-1] in (".", "!", "?"), f"Chunk {i} missing terminal punctuation: '{chunk}'"
            # Assert smart quotes were removed
            assert "“" not in chunk and "”" not in chunk

    def test_clause_level_prosodic_segmentation(self):
        """Verify long compound sentences are segmented at natural clause boundaries for breathing pauses."""
        chunker = TextChunker()
        text = "Because Congress could not regulate trade or collect taxes directly, states imposed conflicting tariffs and left the national treasury chronically underfunded."
        chunks = chunker.chunk_text(text)
        assert len(chunks) == 2
        assert chunks[0] == "Because Congress could not regulate trade or collect taxes directly."
        assert chunks[1] == "States imposed conflicting tariffs and left the national treasury chronically underfunded."
        for c in chunks:
            assert c[0].isupper()
            assert c[-1] in (".", "!", "?")


class TestAudioStitcher:
    """AudioStitcher boundary crossfading and concatenation verification."""

    def test_stitch_audio_arrays_and_verify_duration(self, temp_dir):
        """Stitch 3 audio arrays and verify 24kHz sample rate and exact combined duration."""
        stitcher = AudioStitcher(sample_rate=TARGET_SAMPLE_RATE, silence_gap_ms=180, fade_ms=30)

        sr = TARGET_SAMPLE_RATE
        durations = [1.0, 1.5, 0.8]  # 3 segments
        segments = []

        for d in durations:
            n_samples = int(d * sr)
            t = np.linspace(0, d, n_samples, endpoint=False, dtype=np.float32)
            tone = 0.5 * np.sin(2 * np.pi * 440.0 * t)
            segments.append(tone)

        out_wav = temp_dir / "stitched_test.wav"
        result_path = stitcher.stitch_to_file(segments, out_wav)

        assert result_path.exists()

        info = sf.info(str(result_path))
        assert info.samplerate == TARGET_SAMPLE_RATE
        assert info.channels == 1
        assert info.subtype == "PCM_16"

        # Expected duration: 1.0 + 0.18 + 1.5 + 0.18 + 0.8 = 3.66s
        expected_duration = sum(durations) + (len(durations) - 1) * 0.18
        assert info.duration == pytest.approx(expected_duration, abs=0.05)


class TestTTSEngine:
    """TTS Engine interface, factory, and end-to-end synthesis verification."""

    def test_engine_factory(self):
        """Verify engine factory instantiates requested backends."""
        mock_engine = get_tts_engine("mock")
        assert isinstance(mock_engine, MockTTSEngine)
        assert isinstance(mock_engine, BaseTTSEngine)

        f5_engine = get_tts_engine("f5")
        assert isinstance(f5_engine, F5TTSEngine)
        assert isinstance(f5_engine, BaseTTSEngine)

    def test_end_to_end_synthesize(self, temp_dir):
        """Run multi-sentence synthesis and verify master WAV file is created in OUTPUTS_DIR."""
        engine = MockTTSEngine()

        # Create a synthetic reference audio file
        ref_path = temp_dir / "ref.wav"
        ref_samples = (0.3 * np.sin(2 * np.pi * 220.0 * np.linspace(0, 3.5, int(3.5 * TARGET_SAMPLE_RATE)))).astype(np.float32)
        pcm_16 = (ref_samples * 32767).astype(np.int16)
        sf.write(str(ref_path), pcm_16, TARGET_SAMPLE_RATE, subtype="PCM_16")

        ref_text = "This is a clean standardized reference audio recording."

        # Target multi-sentence text to trigger chunking and stitching
        full_text = (
            "First sentence introducing the voice clone studio. "
            "Second sentence demonstrating modular zero-shot text to speech synthesis. "
            "Third sentence confirming that audio chunks are cleanly stitched together with silence gaps."
        )

        out_path = OUTPUTS_DIR / "phase2_verification_master.wav"

        meta = engine.synthesize(
            ref_audio_path=ref_path,
            ref_text=ref_text,
            full_text=full_text,
            output_path=out_path,
            speed=1.0,
        )

        # 1. Output verification
        assert out_path.exists()
        assert meta["output_path"] == str(out_path)
        assert meta["chunks"] >= 2
        assert len(meta["text_chunks"]) == meta["chunks"]

        # 2. File specs verification
        info = sf.info(str(out_path))
        assert info.samplerate == TARGET_SAMPLE_RATE
        assert info.channels == TARGET_CHANNELS
        assert info.subtype == "PCM_16"
        assert info.duration > 2.0
        assert out_path.stat().st_size > 5000

        # 3. Execution timer metrics verification
        assert "generation_time_sec" in meta
        assert meta["generation_time_sec"] > 0
        assert "synthesis_time_sec" in meta
        assert meta["synthesis_time_sec"] >= 0
        assert "stitch_time_sec" in meta
        assert meta["stitch_time_sec"] >= 0


if __name__ == "__main__":
    pytest.main(["-v", str(Path(__file__))])
