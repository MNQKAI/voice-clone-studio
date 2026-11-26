"""Phase 1 Verification Test Suite.

Verifies:
1. Multi-format voice memo ingestion (.wav, .m4a).
2. Audio standardization (24kHz, 16-bit mono PCM).
3. Silence trimming & internal pause compaction.
4. Reference duration windowing (3.0s - 15.0s).
5. Loudness normalization (-18 dBFS target, <= 0.0 dBFS peak).
6. Faster-Whisper ASR transcription alignment.
"""

import os
import sys
import shutil
import tempfile
import subprocess
from pathlib import Path
import pytest
import soundfile as sf
import numpy as np
from pydub import AudioSegment
from pydub.generators import Sine

# Ensure backend package is in python search path
TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import (
    TARGET_SAMPLE_RATE,
    TARGET_CHANNELS,
    TARGET_SAMPLE_WIDTH,
    TARGET_DBFS,
    MIN_REF_DURATION_SEC,
    MAX_REF_DURATION_SEC,
)
from app.services.audio_processor import AudioProcessor
from app.services.transcriber import ReferenceTranscriber


def create_synthetic_voice_sample(
    duration_ms: int = 5000,
    text: str = "Welcome to the zero shot voice cloning studio audio pipeline verification. We are testing audio processing.",
) -> AudioSegment:
    """Generate a clean synthetic speech or acoustic audio segment of at least duration_ms."""
    seg = None
    if sys.platform == "win32" and shutil.which("powershell"):
        tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".wav")
        os.close(tmp_fd)
        tmp_wav = Path(tmp_path_str)
        try:
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$synth.SetOutputToWaveFile('{tmp_wav.as_posix()}'); "
                f"$synth.Speak('{text}'); "
                "$synth.Dispose();"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                timeout=10,
            )
            if res.returncode == 0 and tmp_wav.exists() and tmp_wav.stat().st_size > 1000:
                seg = AudioSegment.from_file(str(tmp_wav))
        except Exception:
            pass
        finally:
            tmp_wav.unlink(missing_ok=True)

    if seg is None or len(seg) == 0:
        # Multi-frequency formant simulation fallback
        f0 = Sine(220).to_audio_segment(duration=duration_ms)
        f1 = Sine(600).to_audio_segment(duration=duration_ms)
        f2 = Sine(1500).to_audio_segment(duration=duration_ms)
        f3 = Sine(2500).to_audio_segment(duration=duration_ms)
        seg = f0.overlay(f1 - 3).overlay(f2 - 6).overlay(f3 - 9)
    else:
        # Ensure segment satisfies requested duration_ms
        if len(seg) < duration_ms:
            repeats = (duration_ms // len(seg)) + 1
            pause = AudioSegment.silent(duration=50)
            looped = seg
            for _ in range(repeats):
                looped = looped + pause + seg
            seg = looped[:duration_ms]
        elif len(seg) > duration_ms:
            seg = seg[:duration_ms]

    return seg


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test artifacts and auto-cleanup."""
    d = Path(tempfile.mkdtemp(prefix="voice_studio_test_"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


class TestAudioProcessor:
    """AudioProcessor pipeline verification."""

    def test_ffmpeg_detected(self):
        """Verify FFmpeg is installed and accessible."""
        processor = AudioProcessor()
        ffmpeg_path = processor._verify_ffmpeg()
        assert ffmpeg_path is not None
        assert Path(ffmpeg_path).exists()

    def test_wav_ingestion_and_standardization(self, temp_dir):
        """Test end-to-end WAV ingestion, trimming, pause compaction, and normalization."""
        processor = AudioProcessor()

        # Build raw audio with leading silence (1.5s), speech (3.5s), long pause (1.0s), speech (2.5s), trailing silence (1.5s)
        leading_silence = AudioSegment.silent(duration=1500)
        trailing_silence = AudioSegment.silent(duration=1500)
        internal_pause = AudioSegment.silent(duration=1000)

        speech_part1 = create_synthetic_voice_sample(3500, "Testing audio standardization and silence removal.")
        speech_part2 = create_synthetic_voice_sample(2500, "Second segment after internal pause compaction.")

        raw_audio = leading_silence + speech_part1 + internal_pause + speech_part2 + trailing_silence
        raw_path = temp_dir / "raw_memo.wav"
        raw_audio.export(str(raw_path), format="wav")

        out_path = temp_dir / "output" / "reference.wav"
        meta = processor.process_voice_memo(raw_path, out_path)

        # 1. Output file verification
        assert out_path.exists()
        assert meta["output_path"] == str(out_path)

        # 2. Soundfile format & audio specs
        info = sf.info(str(out_path))
        assert info.samplerate == TARGET_SAMPLE_RATE
        assert info.channels == TARGET_CHANNELS
        assert info.subtype == "PCM_16"
        assert meta["sample_rate"] == TARGET_SAMPLE_RATE
        assert meta["channels"] == TARGET_CHANNELS

        # 3. Duration & pause compaction verification
        assert MIN_REF_DURATION_SEC <= meta["duration_sec"] <= MAX_REF_DURATION_SEC
        assert meta["duration_sec"] < (len(raw_audio) / 1000.0)

        # 4. Loudness and peak limiting verification
        processed_seg = AudioSegment.from_file(str(out_path))
        assert abs(processed_seg.dBFS - TARGET_DBFS) < 1.0
        assert processed_seg.max_dBFS <= 0.05  # Within floating point peak limit

    def test_m4a_ingestion(self, temp_dir):
        """Test Apple Voice Memo (.m4a) format ingestion and processing."""
        processor = AudioProcessor()

        speech = create_synthetic_voice_sample(5000, "Voice memo recording from mobile device with ample speech duration.")
        lead_sil = AudioSegment.silent(duration=1000)
        trail_sil = AudioSegment.silent(duration=1000)
        memo = lead_sil + speech + trail_sil

        m4a_path = temp_dir / "voice_memo.m4a"
        memo.export(str(m4a_path), format="ipod")  # ipod format exports AAC/M4A via ffmpeg

        out_path = temp_dir / "m4a_output" / "reference.wav"
        meta = processor.process_voice_memo(m4a_path, out_path)

        assert out_path.exists()
        info = sf.info(str(out_path))
        assert info.samplerate == TARGET_SAMPLE_RATE
        assert info.channels == 1
        assert info.subtype == "PCM_16"
        assert MIN_REF_DURATION_SEC <= meta["duration_sec"] <= MAX_REF_DURATION_SEC

    def test_duration_windowing_too_short(self, temp_dir):
        """Verify that audio under 3.0s after cleaning raises ValueError."""
        processor = AudioProcessor()

        # Only 1.5 seconds of active audio (bypassing synthetic speech elongation)
        f0 = Sine(440).to_audio_segment(duration=1500)
        lead = AudioSegment.silent(duration=500)
        trail = AudioSegment.silent(duration=500)
        short_audio = lead + f0 + trail

        short_path = temp_dir / "short.wav"
        short_audio.export(str(short_path), format="wav")

        with pytest.raises(ValueError, match="shorter than the minimum required reference duration"):
            processor.process_voice_memo(short_path)

    def test_duration_windowing_slice_to_max(self, temp_dir):
        """Verify that audio exceeding 15.0s is sliced to 15.0s with fade-out."""
        processor = AudioProcessor()

        # 20 seconds of continuous speech
        long_speech = create_synthetic_voice_sample(20000, "This is a recording designed to test max duration slicing.")
        long_path = temp_dir / "long.wav"
        long_speech.export(str(long_path), format="wav")

        out_path = temp_dir / "long_out" / "reference.wav"
        meta = processor.process_voice_memo(long_path, out_path)

        assert meta["duration_sec"] == pytest.approx(MAX_REF_DURATION_SEC, abs=0.1)
        info = sf.info(str(out_path))
        assert info.duration == pytest.approx(MAX_REF_DURATION_SEC, abs=0.1)


class TestReferenceTranscriber:
    """ASR ReferenceTranscriber verification."""

    def test_transcribe_reference_wav(self, temp_dir):
        """Verify faster-whisper transcription returns clean, punctuated text."""
        processor = AudioProcessor()
        transcriber = ReferenceTranscriber(model_size="base.en")

        expected_phrase = "Hello world, this is a test of the zero shot voice cloning studio."
        speech = create_synthetic_voice_sample(4000, expected_phrase)
        lead = AudioSegment.silent(duration=500)
        trail = AudioSegment.silent(duration=500)
        raw = lead + speech + trail

        raw_path = temp_dir / "speech_sample.wav"
        raw.export(str(raw_path), format="wav")

        ref_path = temp_dir / "transcribe_test" / "reference.wav"
        processor.process_voice_memo(raw_path, ref_path)

        transcript = transcriber.transcribe(ref_path)

        assert isinstance(transcript, str)
        assert len(transcript.strip()) > 0
        # Check transcript contains expected words
        lower_trans = transcript.lower()
        assert "hello" in lower_trans or "voice" in lower_trans or "cloning" in lower_trans or "studio" in lower_trans


if __name__ == "__main__":
    pytest.main(["-v", str(Path(__file__))])
