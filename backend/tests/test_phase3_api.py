"""Phase 3 API Integration Test Suite.

Verifies:
1. GET /api/health returns active hardware and backend status.
2. POST /api/voices/clone ingests multipart audio and returns VoiceProfile.
3. GET /api/voices lists profiles.
4. GET /api/voices/{voice_id}/sample streams reference WAV audio.
5. POST /api/tts/generate synthesizes speech and logs to history.
6. GET /api/tts/audio/{job_id} streams synthesized WAV master audio.
7. GET /api/tts/history returns past generation records.
8. DELETE /api/voices/{voice_id} removes voice profile.
"""

import os
import sys
import io
import shutil
import tempfile
from pathlib import Path
import pytest
import soundfile as sf
import numpy as np
from fastapi.testclient import TestClient

# Ensure backend package is in python search path
TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use Mock TTS engine for high-speed, deterministic API testing
os.environ["TTS_BACKEND"] = "mock"

from app.main import app
from app.config import TARGET_SAMPLE_RATE
from app.services.voice_manager import VoiceManager
import app.api.routes_voices as routes_voices
import app.api.routes_tts as routes_tts


def create_test_wav_bytes(duration_sec: float = 4.0) -> bytes:
    """Generate in-memory 24kHz mono PCM WAV bytes with harmonic acoustic content."""
    n_samples = int(duration_sec * TARGET_SAMPLE_RATE)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False, dtype=np.float32)
    signal = 0.4 * np.sin(2 * np.pi * 220.0 * t) + 0.2 * np.sin(2 * np.pi * 880.0 * t)
    pcm_16 = (signal * 32767).astype(np.int16)

    bio = io.BytesIO()
    sf.write(bio, pcm_16, TARGET_SAMPLE_RATE, format="WAV", subtype="PCM_16")
    bio.seek(0)
    return bio.read()


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    """FastAPI TestClient fixture with isolated test storage."""
    temp_dir = tmp_path_factory.mktemp("test_voice_storage")
    test_voices = temp_dir / "voices"
    test_outputs = temp_dir / "outputs"
    test_voices.mkdir()
    test_outputs.mkdir()

    test_manager = VoiceManager(voices_dir=test_voices, outputs_dir=test_outputs)

    # Save original managers
    orig_voices_mgr = routes_voices._voice_manager
    orig_tts_mgr = routes_tts._voice_manager
    orig_tts_engine = routes_tts._tts_engine

    routes_voices._voice_manager = test_manager
    routes_tts._voice_manager = test_manager
    routes_tts._tts_engine = None  # Will instantiate MockTTSEngine due to TTS_BACKEND=mock

    with TestClient(app) as test_client:
        yield test_client

    # Restore originals
    routes_voices._voice_manager = orig_voices_mgr
    routes_tts._voice_manager = orig_tts_mgr
    routes_tts._tts_engine = orig_tts_engine
    shutil.rmtree(temp_dir, ignore_errors=True)


class TestPhase3API:
    """Integration test suite for FastAPI voice cloning and TTS endpoints."""

    def test_health_endpoint(self, client: TestClient):
        """Verify GET /api/health returns system device and status."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["device"] in ("cuda", "mps", "cpu")
        assert data["tts_backend"] == "mock"
        assert isinstance(data["saved_voices_count"], int)

    def test_voice_cloning_and_lifecycle(self, client: TestClient):
        """Test full voice profile lifecycle: clone -> list -> sample -> tts -> delete."""
        wav_bytes = create_test_wav_bytes(4.0)
        custom_transcript = "Welcome to the zero shot voice cloning studio API verification."

        # 1. POST /api/voices/clone
        clone_res = client.post(
            "/api/voices/clone",
            files={"file": ("reference_memo.wav", wav_bytes, "audio/wav")},
            data={
                "name": "Integration Test Voice",
                "transcript": custom_transcript,
            },
        )
        assert clone_res.status_code == 201, clone_res.text
        voice_data = clone_res.json()

        voice_id = voice_data["id"]
        assert voice_id is not None
        assert voice_data["name"] == "Integration Test Voice"
        assert voice_data["reference_text"] == custom_transcript
        assert voice_data["duration_sec"] > 2.0
        assert voice_data["sample_url"] == f"/api/voices/{voice_id}/sample"

        # 2. GET /api/voices
        list_res = client.get("/api/voices")
        assert list_res.status_code == 200
        voices = list_res.json()
        assert any(v["id"] == voice_id for v in voices)

        # 3. GET /api/voices/{voice_id}/sample
        sample_res = client.get(f"/api/voices/{voice_id}/sample")
        assert sample_res.status_code == 200
        assert "audio/wav" in sample_res.headers["content-type"]
        assert len(sample_res.content) > 1000

        # Verify streamed audio is valid WAV
        sample_info = sf.info(io.BytesIO(sample_res.content))
        assert sample_info.samplerate == TARGET_SAMPLE_RATE
        assert sample_info.channels == 1

        # 4. POST /api/tts/generate with text exceeding 200 chars to guarantee >= 2 chunks
        tts_text = (
            "This is the first sentence synthesized by the FastAPI zero-shot voice cloning studio backend. "
            "Here is the second sentence demonstrating modular neural speech generation and natural phrasing. "
            "And finally, this third sentence confirms that multi-sentence chunking and crossfade stitching are fully functional."
        )
        gen_res = client.post(
            "/api/tts/generate",
            json={
                "voice_id": voice_id,
                "text": tts_text,
                "speed": 1.0,
            },
        )
        assert gen_res.status_code == 200, gen_res.text
        gen_data = gen_res.json()

        job_id = gen_data["job_id"]
        assert job_id is not None
        assert gen_data["voice_id"] == voice_id
        assert gen_data["chunks_count"] >= 2
        assert gen_data["duration_sec"] > 1.0
        assert gen_data["audio_url"] == f"/api/tts/audio/{job_id}"
        assert gen_data.get("generation_time_sec") is not None
        assert gen_data["generation_time_sec"] > 0
        assert gen_data.get("synthesis_time_sec") is not None
        assert gen_data.get("stitch_time_sec") is not None

        # 5. GET /api/tts/audio/{job_id}
        audio_res = client.get(f"/api/tts/audio/{job_id}")
        assert audio_res.status_code == 200
        assert "audio/wav" in audio_res.headers["content-type"]
        assert len(audio_res.content) > 1000

        # Verify master audio is valid 24kHz PCM WAV
        master_info = sf.info(io.BytesIO(audio_res.content))
        assert master_info.samplerate == TARGET_SAMPLE_RATE
        assert master_info.channels == 1
        assert master_info.duration > 1.0

        # 6. GET /api/tts/history
        history_res = client.get("/api/tts/history")
        assert history_res.status_code == 200
        history = history_res.json()
        assert len(history) > 0
        assert history[0]["job_id"] == job_id

        # 7. DELETE /api/voices/{voice_id}
        del_res = client.delete(f"/api/voices/{voice_id}")
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "deleted"

        # Verify 404 after deletion
        sample_404 = client.get(f"/api/voices/{voice_id}/sample")
        assert sample_404.status_code == 404

    def test_voice_rename_endpoints(self, client: TestClient):
        """Verify PATCH /api/voices/{voice_id} and PUT alias rename behavior and validation."""
        # 1. Create a voice
        wav_bytes = create_test_wav_bytes(3.5)
        clone_res = client.post(
            "/api/voices/clone",
            data={"name": "Initial Name", "transcript": "Testing voice rename endpoints."},
            files={"file": ("test_memo.wav", wav_bytes, "audio/wav")},
        )
        assert clone_res.status_code == 201
        voice_id = clone_res.json()["id"]

        # 2. Rename via PATCH
        patch_res = client.patch(f"/api/voices/{voice_id}", json={"name": "Renamed Via Patch"})
        assert patch_res.status_code == 200
        assert patch_res.json()["name"] == "Renamed Via Patch"

        # Verify persisted via GET
        get_res = client.get("/api/voices")
        assert any(v["id"] == voice_id and v["name"] == "Renamed Via Patch" for v in get_res.json())

        # 3. Rename via PUT alias
        put_res = client.put(f"/api/voices/{voice_id}", json={"name": "Renamed Via Put"})
        assert put_res.status_code == 200
        assert put_res.json()["name"] == "Renamed Via Put"

        # 4. Validation: empty name -> 400 or 422
        bad_name_res = client.patch(f"/api/voices/{voice_id}", json={"name": "   "})
        assert bad_name_res.status_code in (400, 422)

        # 5. Non-existent voice -> 404
        missing_res = client.patch("/api/voices/non-existent-uuid", json={"name": "New Name"})
        assert missing_res.status_code == 404

        # Clean up
        client.delete(f"/api/voices/{voice_id}")


if __name__ == "__main__":
    pytest.main(["-v", str(Path(__file__))])
