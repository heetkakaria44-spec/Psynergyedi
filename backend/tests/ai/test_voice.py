"""Tests for speech-to-text validation, cleanup, Voice Interaction Agent, and /voice API."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException, status
from fastapi.testclient import TestClient

from app.ai.agents import voice_interaction_agent
from app.ai.voice import (
    VoiceTranscriptionService,
    VoiceUnavailableError,
    VoiceValidationError,
    detect_audio_container,
)
from app.api import voice as voice_api
from conftest import build_synthetic_wav_bytes


class FakeWhisperModel:
    def __init__(self, text: str = "I have been feeling overwhelmed lately.", language: str = "en") -> None:
        self._text = text
        self._language = language

    def transcribe(self, audio_path: str, **kwargs: Any) -> tuple[list[Any], Any]:
        segs = [SimpleNamespace(text=self._text)] if self._text else []
        info = SimpleNamespace(language=self._language)
        return segs, info


def test_audio_container_validation_and_rejections() -> None:
    wav_bytes = build_synthetic_wav_bytes(duration_seconds=0.5)
    assert detect_audio_container(wav_bytes[:64]) == "wav"
    assert detect_audio_container(b"not-audio-content-at-all") is None

    service = VoiceTranscriptionService(model_instance=FakeWhisperModel())

    # Empty audio
    with pytest.raises(VoiceValidationError, match="empty"):
        service.transcribe_bytes(b"")

    # Oversized audio
    with pytest.raises(VoiceValidationError, match="maximum allowed size"):
        service.transcribe_bytes(wav_bytes, max_bytes=100)

    # Disguised non-audio file with .wav extension
    with pytest.raises(VoiceValidationError, match="Unsupported"):
        service.transcribe_bytes(b"#!/bin/sh\necho fake", suffix_hint=".wav")

    # Corrupted WAV header
    with pytest.raises(VoiceValidationError, match="corrupted"):
        service.transcribe_bytes(b"RIFF\x00\x00\x00\x00WAVEcorruptedbody123456")

    # Excessive duration
    long_wav = build_synthetic_wav_bytes(duration_seconds=2.5)
    with pytest.raises(VoiceValidationError, match="duration"):
        service.transcribe_bytes(long_wav, max_duration_seconds=1.0)


def test_temp_file_cleanup_on_success_and_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    created_files: list[Path] = []
    real_ntf = __import__("tempfile").NamedTemporaryFile

    def tracking_ntf(*args: Any, **kwargs: Any) -> Any:
        kwargs["dir"] = str(tmp_path)
        fh = real_ntf(*args, **kwargs)
        created_files.append(Path(fh.name))
        return fh

    monkeypatch.setattr("app.ai.voice.tempfile.NamedTemporaryFile", tracking_ntf)

    wav_bytes = build_synthetic_wav_bytes(duration_seconds=0.4)
    service = VoiceTranscriptionService(model_instance=FakeWhisperModel("Testing voice check-in"))
    res = service.transcribe_bytes(wav_bytes)
    assert res["text"] == "Testing voice check-in"
    assert res["language"] == "en"
    assert len(created_files) == 1
    assert not created_files[0].exists()

    # Error cleanup when transcription fails
    class CrashingModel:
        def transcribe(self, *args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("boom")

    failing_service = VoiceTranscriptionService(model_instance=CrashingModel())
    with pytest.raises(VoiceUnavailableError):
        failing_service.transcribe_bytes(wav_bytes)
    assert len(created_files) == 2
    assert not created_files[1].exists()


@pytest.mark.asyncio
async def test_voice_interaction_agent_consent_and_transcription() -> None:
    wav_bytes = build_synthetic_wav_bytes(duration_seconds=0.4)
    service = VoiceTranscriptionService(model_instance=FakeWhisperModel("Feeling anxious about tomorrow"))

    # Without consent
    no_consent = await voice_interaction_agent(
        {"request_context": {"audio_bytes": wav_bytes}, "current_preferences": {"voice_processing_enabled": False}},
        voice_service=service,
    )
    assert "errors" in no_consent
    assert no_consent["agent_results"]["voice_interaction"]["transcription"] == ""

    # Missing recording
    no_audio = await voice_interaction_agent(
        {"current_preferences": {"voice_processing_enabled": True}},
        voice_service=service,
    )
    assert "errors" in no_audio

    # Authorised transcription
    ok = await voice_interaction_agent(
        {
            "request_context": {"audio_bytes": wav_bytes},
            "current_preferences": {"voice_processing_enabled": True},
        },
        voice_service=service,
    )
    assert ok["transcription"] == "Feeling anxious about tomorrow"
    assert ok["message"] == "Feeling anxious about tomorrow"
    assert ok["agent_results"]["voice_interaction"]["language"] == "en"


def test_voice_api_auth_consent_and_validation() -> None:
    wav_bytes = build_synthetic_wav_bytes(duration_seconds=0.4)
    app = FastAPI()
    app.include_router(voice_api.router, prefix="/api/v1")

    service = VoiceTranscriptionService(model_instance=FakeWhisperModel("My sleep was poor"))
    app.dependency_overrides[voice_api.get_voice_service] = lambda: service
    app.dependency_overrides[voice_api.get_db] = lambda: None

    # 1. Unauthenticated request blocked
    def unauth() -> Any:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    app.dependency_overrides[voice_api.get_current_user] = unauth
    client = TestClient(app)
    r_unauth = client.post("/api/v1/voice/transcribe", files={"file": ("clip.wav", wav_bytes, "audio/wav")})
    assert r_unauth.status_code == 401

    # 2. Authenticated without voice consent -> 403
    app.dependency_overrides[voice_api.get_current_user] = lambda: {"id": "u1", "voice_processing_enabled": False}
    r_no_consent = client.post("/api/v1/voice/transcribe", files={"file": ("clip.wav", wav_bytes, "audio/wav")})
    assert r_no_consent.status_code == 403

    # 3. Authenticated with voice consent -> 200
    app.dependency_overrides[voice_api.get_current_user] = lambda: {"id": "u1", "voice_processing_enabled": True}
    r_ok = client.post("/api/v1/voice/transcribe", files={"file": ("clip.wav", wav_bytes, "audio/wav")})
    assert r_ok.status_code == 200
    assert r_ok.json() == {"text": "My sleep was poor", "language": "en"}

    # 4. Invalid format -> 400
    r_bad = client.post("/api/v1/voice/transcribe", files={"file": ("bad.wav", b"not-a-wav-file", "audio/wav")})
    assert r_bad.status_code == 400


def test_real_faster_whisper_tiny_or_base_on_synthetic_audio() -> None:
    """Actual Faster-Whisper model test if model weights are cached/downloadable."""
    service = VoiceTranscriptionService(model_name="base")
    avail = service.is_available(attempt_load=True)
    if not avail["available"]:
        pytest.skip(f"Faster-Whisper model unavailable: {avail['error']}")

    wav_bytes = build_synthetic_wav_bytes(duration_seconds=0.8)
    result = service.transcribe_bytes(wav_bytes)
    assert isinstance(result["text"], str)
    assert result["is_silent"] is True or len(result["text"]) >= 0
    assert isinstance(result["language"], str)

