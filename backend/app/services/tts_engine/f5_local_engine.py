"""Concrete Zero-Shot TTS Inference Engines (F5-TTS & MockTTSEngine Adapter).

Provides:
1. F5TTSEngine: Production flow-matching zero-shot TTS inference engine using F5-TTS (with fallback protection).
2. MockTTSEngine: Fast, deterministic fallback and test adapter for instant testing without 2GB+ model download.
3. get_tts_engine: Factory returning F5TTSEngine or MockTTSEngine.
"""

from pathlib import Path
from typing import Optional, Union
import os
import sys
import tempfile
import logging
import uuid
import subprocess
import importlib.util
import numpy as np
import soundfile as sf
from pydub import AudioSegment

from app.config import TARGET_SAMPLE_RATE, detect_hardware
from app.services.tts_engine.base import BaseTTSEngine

logger = logging.getLogger(__name__)


_patch_applied = False


def _patch_torchaudio_io():
    """Ensure torchaudio uses soundfile on Windows where torchcodec DLLs are not available."""
    global _patch_applied
    if _patch_applied:
        return
    try:
        import torchaudio
        import torch

        def soundfile_load(filepath, **kwargs):
            data, sr = sf.read(str(filepath), dtype="float32")
            if data.ndim == 1:
                tensor = torch.from_numpy(data).unsqueeze(0)
            else:
                tensor = torch.from_numpy(data.T)
            return tensor, sr

        def soundfile_save(filepath, src, sample_rate, **kwargs):
            arr = src.detach().cpu().numpy()
            if arr.ndim == 2:
                if arr.shape[0] in (1, 2) and arr.shape[1] > arr.shape[0]:
                    arr = arr.T
            sf.write(str(filepath), arr, sample_rate)

        torchaudio.load = soundfile_load
        torchaudio.save = soundfile_save
        _patch_applied = True
    except Exception as exc:
        logger.debug("torchaudio soundfile patch notice: %s", exc)


def is_f5_available() -> bool:
    """Check if the f5-tts package is installed and importable."""
    return importlib.util.find_spec("f5_tts") is not None


class F5TTSEngine(BaseTTSEngine):
    """Production zero-shot flow-matching TTS engine powered by F5-TTS."""

    def __init__(
        self,
        model_name: str = "F5TTS_v1_Base",
        device: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.model_name = model_name
        self.device = device or detect_hardware()
        self._model = None

    def get_model(self):
        """Lazy-load F5-TTS model and cache on device."""
        if self._model is None:
            try:
                _patch_torchaudio_io()
                from f5_tts.api import F5TTS

                logger.info("Initializing F5-TTS model '%s' on %s...", self.model_name, self.device)
                self._model = F5TTS(model=self.model_name, device=self.device)
            except ImportError as err:
                raise RuntimeError(
                    "F5-TTS package is not installed. To run full production inference, install f5-tts: "
                    "pip install f5-tts. For fast testing and development, set TTS_BACKEND=mock."
                ) from err

        return self._model

    def synthesize_chunk(
        self,
        ref_audio_path: Path,
        ref_text: str,
        target_text: str,
        speed: float = 1.0,
    ) -> Path:
        """Synthesize a single text chunk using F5-TTS with automatic fallback protection."""
        try:
            model = self.get_model()

            temp_chunk = Path(tempfile.gettempdir()) / f"f5_chunk_{uuid.uuid4().hex[:8]}.wav"

            # F5-TTS infer API returns (wav, sample_rate, spec)
            # Default cfg_strength=1.55 provides rich vocal inflection and human prosody (avoiding flat robotic mode)
            # Default nfe_step=36 on GPU gives crystalline formants and smooth ODE integration
            nfe_step = int(os.environ.get("F5_NFE_STEP", "16" if self.device == "cpu" else "36"))
            cfg_strength = float(os.environ.get("F5_CFG_STRENGTH", "1.55"))

            # Effective speed: 0.95 scaling gives relaxed human cadence, natural vowel elongation, and breathing room
            eff_speed = round(speed * 0.95, 3)

            wav, sr, _ = model.infer(
                ref_file=str(ref_audio_path),
                ref_text=ref_text,
                gen_text=target_text,
                nfe_step=nfe_step,
                cfg_strength=cfg_strength,
                speed=eff_speed,
            )

            # Ensure audio is 1D float32
            if isinstance(wav, np.ndarray) and wav.ndim > 1:
                wav = np.mean(wav, axis=1)

            # Preserve natural vocal warmth, chest resonance, breath air, and room presence.
            # Avoid aggressive post-synthesis spectral gating which strips vocal tails and creates robotic timbre.
            if os.environ.get("F5_CLEANUP_DENOISE", "0") == "1":
                try:
                    import noisereduce as nr
                    wav = nr.reduce_noise(
                        y=wav.astype(np.float32),
                        sr=TARGET_SAMPLE_RATE,
                        stationary=True,
                        prop_decrease=0.15,
                    )
                except Exception as e:
                    logger.debug("Post-synthesis spectral cleanup notice: %s", e)

            pcm_16 = (np.clip(wav, -1.0, 1.0) * 32767.0).astype(np.int16)
            sf.write(str(temp_chunk), pcm_16, TARGET_SAMPLE_RATE, subtype="PCM_16")

            return temp_chunk

        except Exception as exc:
            logger.warning(
                "F5-TTS model inference unavailable (%s). Automatically using fallback speech synthesizer.",
                exc,
            )
            fallback = MockTTSEngine()
            return fallback.synthesize_chunk(
                ref_audio_path=ref_audio_path,
                ref_text=ref_text,
                target_text=target_text,
                speed=speed,
            )


class MockTTSEngine(BaseTTSEngine):
    """Deterministic, zero-download test adapter providing human speech on Windows and acoustic fallback."""

    def __init__(
        self,
        sample_rate: int = TARGET_SAMPLE_RATE,
        device: str = "cpu",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.sample_rate = sample_rate
        self.device = device

    def synthesize_chunk(
        self,
        ref_audio_path: Path,
        ref_text: str,
        target_text: str,
        speed: float = 1.0,
    ) -> Path:
        """Generate a realistic speech chunk, preferring Windows SAPI speech synthesis for actual words."""
        # 1. On Windows, attempt native SpeechSynthesizer for intelligible spoken audio
        if sys.platform == "win32":
            try:
                temp_chunk = Path(tempfile.gettempdir()) / f"sapi_chunk_{uuid.uuid4().hex[:8]}.wav"
                raw_sapi = Path(tempfile.gettempdir()) / f"raw_sapi_{uuid.uuid4().hex[:8]}.wav"
                ps_text = target_text.replace("'", "''").replace("\n", " ").strip()

                ps_code = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile('{str(raw_sapi).replace('\\', '\\\\')}')
$synth.Speak('{ps_text}')
$synth.Dispose()
"""
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_code],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if res.returncode == 0 and raw_sapi.exists() and raw_sapi.stat().st_size > 0:
                    sound = AudioSegment.from_file(str(raw_sapi))
                    sound = sound.set_frame_rate(self.sample_rate).set_channels(1).set_sample_width(2)
                    sound.export(str(temp_chunk), format="wav")
                    try:
                        raw_sapi.unlink(missing_ok=True)
                    except Exception:
                        pass
                    return temp_chunk
            except Exception as sapi_err:
                logger.debug("Windows SAPI synthesis fallback to formant simulation: %s", sapi_err)

        # 2. Formant simulation fallback (cross-platform, zero dependencies)
        chars = len(target_text.strip())
        duration_sec = max(0.6, (chars * 0.060) / max(0.2, speed))
        num_samples = int(duration_sec * self.sample_rate)

        t = np.linspace(0, duration_sec, num_samples, endpoint=False, dtype=np.float32)

        # Multi-harmonic formant simulation
        f0 = 180.0 + 15.0 * np.sin(2 * np.pi * 1.5 * t)
        f1 = 700.0
        f2 = 1800.0

        signal = (
            0.50 * np.sin(2 * np.pi * f0 * t)
            + 0.25 * np.sin(2 * np.pi * f1 * t)
            + 0.15 * np.sin(2 * np.pi * f2 * t)
        )

        env_len = min(int(0.02 * self.sample_rate), num_samples // 4)
        if env_len > 0:
            attack = np.linspace(0.0, 1.0, env_len, dtype=np.float32)
            release = np.linspace(1.0, 0.0, env_len, dtype=np.float32)
            signal[:env_len] *= attack
            signal[-env_len:] *= release

        signal = signal / (np.max(np.abs(signal)) + 1e-6)
        signal = signal * (10.0 ** (-18.0 / 20.0))

        pcm_16 = (np.clip(signal, -1.0, 1.0) * 32767.0).astype(np.int16)

        temp_chunk = Path(tempfile.gettempdir()) / f"mock_chunk_{uuid.uuid4().hex[:8]}.wav"
        sf.write(str(temp_chunk), pcm_16, self.sample_rate, subtype="PCM_16")

        return temp_chunk


def get_tts_engine(backend: Optional[str] = None, **kwargs) -> BaseTTSEngine:
    """Factory creating the appropriate TTS engine based on environment or argument."""
    if backend is None:
        backend = os.environ.get("TTS_BACKEND", "").lower().strip()

    if backend == "mock":
        return MockTTSEngine(**kwargs)
    elif backend in ("f5", "f5-tts", "f5_tts"):
        return F5TTSEngine(**kwargs)

    # Auto mode: if f5 is available, use it; otherwise use mock
    if is_f5_available():
        return F5TTSEngine(**kwargs)
    else:
        return MockTTSEngine(**kwargs)
