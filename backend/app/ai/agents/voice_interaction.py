"""Voice Interaction Agent wrapping Faster-Whisper transcription safely."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from app.ai.voice import (
    VoiceTranscriptionService,
    VoiceUnavailableError,
    VoiceValidationError,
    get_voice_service,
)


def _has_voice_consent(state: dict[str, Any]) -> bool:
    """Enforce canonical voice_processing_consent (defaults strictly to False)."""
    user_ctx = state.get("user_context")
    if isinstance(user_ctx, dict):
        consent = user_ctx.get("consent")
        if isinstance(consent, dict) and "voice_processing_consent" in consent:
            return bool(consent["voice_processing_consent"])
        if "voice_processing_consent" in user_ctx:
            return bool(user_ctx["voice_processing_consent"])
        nested = user_ctx.get("preferences")
        if isinstance(nested, dict) and "voice_processing_consent" in nested:
            return bool(nested["voice_processing_consent"])

    prefs = state.get("current_preferences")
    if isinstance(prefs, dict) and "voice_processing_consent" in prefs:
        return bool(prefs["voice_processing_consent"])

    return False


async def voice_interaction_agent(
    state: dict[str, Any],
    *,
    voice_service: VoiceTranscriptionService | None = None,
) -> dict[str, Any]:
    """Transcribe authorised audio input outside the async event loop."""
    existing_results = dict(state.get("agent_results") or {})
    errors = list(state.get("errors") or [])

    if not _has_voice_consent(state):
        errors.append("Voice processing consent is required before transcribing audio.")
        return {
            "errors": errors,
            "agent_results": {
                **existing_results,
                "voice_interaction": {
                    "language": None,
                    "transcription": "",
                    "error": "Voice processing consent not granted.",
                },
            },
        }

    audio_path = state.get("audio_path")
    request_ctx = state.get("request_context") if isinstance(state.get("request_context"), dict) else {}
    audio_bytes = request_ctx.get("audio_bytes")
    cleanup_path = bool(request_ctx.get("cleanup_audio_path", False))

    if not audio_path and not audio_bytes:
        errors.append("No audio recording was provided for transcription.")
        return {
            "errors": errors,
            "agent_results": {
                **existing_results,
                "voice_interaction": {
                    "language": None,
                    "transcription": "",
                    "error": "Missing audio recording.",
                },
            },
        }

    service = voice_service or get_voice_service()
    try:
        if audio_bytes is not None:
            result = await asyncio.to_thread(service.transcribe_bytes, audio_bytes)
        else:
            result = await asyncio.to_thread(service.transcribe_file, str(audio_path))

        text = result["text"]
        language = result["language"]
        return {
            "transcription": text,
            "message": text if text else str(state.get("message") or ""),
            "agent_results": {
                **existing_results,
                "voice_interaction": {
                    "language": language,
                    "transcription": text,
                    "is_silent": result.get("is_silent", False),
                    "duration_seconds": result.get("duration_seconds"),
                },
            },
        }
    except (VoiceValidationError, VoiceUnavailableError) as exc:
        errors.append(str(exc))
        return {
            "errors": errors,
            "agent_results": {
                **existing_results,
                "voice_interaction": {
                    "language": None,
                    "transcription": "",
                    "error": str(exc),
                },
            },
        }
    finally:
        if cleanup_path and audio_path:
            p = Path(str(audio_path))
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
