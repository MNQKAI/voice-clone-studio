from pathlib import Path
import os
import sys

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
VOICES_DIR = Path(os.environ.get("VOICES_DIR", DATA_DIR / "voices"))
OUTPUTS_DIR = Path(os.environ.get("OUTPUTS_DIR", DATA_DIR / "outputs"))

# Auto-create directories on import
DATA_DIR.mkdir(parents=True, exist_ok=True)
VOICES_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Audio Standardization Constants
TARGET_SAMPLE_RATE = 24000        # 24kHz for modern flow-matching TTS models
TARGET_CHANNELS = 1               # Mono
TARGET_SAMPLE_WIDTH = 2           # 16-bit PCM (2 bytes)
TARGET_DBFS = -18.0               # Loudness normalization target (dBFS)
SILENCE_THRESH_DBFS = -40         # Silence detection threshold (dBFS)
MIN_REF_DURATION_SEC = 3.0        # Minimum voice reference window (seconds)
MAX_REF_DURATION_SEC = 7.0        # Optimal voice reference window for zero-shot flow-matching TTS

# Whisper ASR Defaults
DEFAULT_WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base.en")


_cached_hardware = None


def detect_hardware() -> str:
    """Auto-detect available compute device: cuda, mps, or cpu.
    
    Can be overridden via DEVICE environment variable.
    """
    global _cached_hardware
    if _cached_hardware is not None:
        return _cached_hardware

    env_device = os.environ.get("DEVICE", "").lower().strip()
    if env_device in ("cuda", "mps", "cpu"):
        _cached_hardware = env_device
        return env_device

    # 1. Check PyTorch CUDA / MPS
    try:
        import torch
        if torch.cuda.is_available():
            _cached_hardware = "cuda"
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            _cached_hardware = "mps"
            return "mps"
    except ImportError:
        pass

    _cached_hardware = "cpu"
    return "cpu"
