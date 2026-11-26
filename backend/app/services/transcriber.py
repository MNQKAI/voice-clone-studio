"""Automatic Speech Recognition (ASR) Reference Transcriber Service.

Uses faster-whisper to transcribe processed voice reference audio files
into clean, punctuated text required for zero-shot acoustic alignment.
"""

from pathlib import Path
from typing import Optional, Union
import logging
import os
import sys

from app.config import DEFAULT_WHISPER_MODEL, detect_hardware

logger = logging.getLogger(__name__)


def _register_cuda_dll_paths() -> None:
    """Ensure Windows finds NVIDIA CUDA / cuBLAS / cuDNN runtime DLLs in site-packages."""
    if sys.platform != "win32":
        return

    try:
        import site
        search_dirs = site.getsitepackages()
        for sdir in search_dirs:
            nvidia_dir = Path(sdir) / "nvidia"
            if nvidia_dir.is_dir():
                for pkg_dir in nvidia_dir.iterdir():
                    bin_dir = pkg_dir / "bin"
                    if bin_dir.is_dir():
                        try:
                            os.add_dll_directory(str(bin_dir))
                        except (AttributeError, OSError):
                            pass
                        current_path = os.environ.get("PATH", "")
                        if str(bin_dir) not in current_path:
                            os.environ["PATH"] = str(bin_dir) + os.pathsep + current_path
    except Exception as e:
        logger.debug("Failed adding CUDA DLL paths: %s", e)


class ReferenceTranscriber:
    """Transcribes reference audio using faster-whisper with automatic device selection."""

    def __init__(
        self,
        model_size: str = DEFAULT_WHISPER_MODEL,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
        download_root: Optional[Union[str, Path]] = None,
    ):
        _register_cuda_dll_paths()

        if device is None:
            try:
                import ctranslate2
                if ctranslate2.get_cuda_device_count() > 0:
                    device = "cuda"
            except Exception:
                pass
        if device is None:
            device = detect_hardware()

        if compute_type is None:
            compute_type = "float16" if device == "cuda" else "int8"

        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.download_root = str(download_root) if download_root else None
        self._model = None

    @property
    def model(self):
        """Lazy-load the WhisperModel on first access with fallback protection."""
        if self._model is None:
            from faster_whisper import WhisperModel

            try:
                logger.info(
                    "Loading faster-whisper model '%s' (device=%s, compute_type=%s)...",
                    self.model_size,
                    self.device,
                    self.compute_type,
                )
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                    download_root=self.download_root,
                )
            except Exception as exc:
                # If CUDA initialization failed, fall back to CPU int8
                if self.device == "cuda":
                    logger.warning(
                        "CUDA Whisper initialization failed (%s). Falling back to CPU (int8)...",
                        exc,
                    )
                    self.device = "cpu"
                    self.compute_type = "int8"
                    self._model = WhisperModel(
                        self.model_size,
                        device="cpu",
                        compute_type="int8",
                        download_root=self.download_root,
                    )
                else:
                    raise exc

        return self._model

    def transcribe(
        self,
        wav_path: Union[str, Path],
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> str:
        """Transcribe an audio file into a clean, punctuated transcript.

        Args:
            wav_path: Path to the reference audio WAV file.
            beam_size: Beam search width (default: 5).
            vad_filter: Enable Voice Activity Detection filtering to remove non-speech.

        Returns:
            Clean, punctuated single-string transcript.
        """
        wav_path = Path(wav_path).resolve()
        if not wav_path.exists():
            raise FileNotFoundError(f"Reference audio not found: {wav_path}")

        logger.info("Transcribing reference audio: %s", wav_path)

        try:
            segments, info = self.model.transcribe(
                str(wav_path),
                beam_size=beam_size,
                vad_filter=vad_filter,
            )

            texts = [segment.text.strip() for segment in segments if segment.text.strip()]
            transcript = " ".join(texts)

        except Exception as exc:
            # Fallback to CPU if CUDA runtime error occurs during inference (e.g. missing cuBLAS DLL)
            if self.device == "cuda":
                logger.warning(
                    "Inference failed on CUDA (%s). Retrying transcription on CPU int8...",
                    exc,
                )
                from faster_whisper import WhisperModel

                self.device = "cpu"
                self.compute_type = "int8"
                self._model = WhisperModel(
                    self.model_size,
                    device="cpu",
                    compute_type="int8",
                    download_root=self.download_root,
                )
                segments, info = self._model.transcribe(
                    str(wav_path),
                    beam_size=beam_size,
                    vad_filter=vad_filter,
                )
                texts = [segment.text.strip() for segment in segments if segment.text.strip()]
                transcript = " ".join(texts)
            else:
                raise exc

        # Normalize whitespace
        cleaned_transcript = " ".join(transcript.split()).strip()
        logger.info("Transcription completed: '%s'", cleaned_transcript)
        return cleaned_transcript
