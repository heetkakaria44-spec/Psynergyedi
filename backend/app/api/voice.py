"""FastAPI endpoint for privacy-aware speech-to-text transcription."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.ai.voice import (
    VoiceTranscriptionService,
    VoiceUnavailableError,
    VoiceValidationError,
    get_max_audio_upload_bytes,
    get_voice_service,
)
from app.core.consent import can_process_voice, get_user_consent
from app.core.security import get_current_user
from app.database.session import get_db

router = APIRouter(
    prefix="/voice",
    tags=["Voice"],
)


class VoiceTranscribeResponse(BaseModel):
    text: str
    language: str


def _resolve_voice_consent(current_user: Any, db: Any) -> bool:
    """Enforce canonical voice_processing_consent via shared consent helpers."""
    if isinstance(current_user, dict):
        if "voice_processing_consent" in current_user:
            return bool(current_user["voice_processing_consent"])
        consent_block = current_user.get("consent")
        if isinstance(consent_block, dict) and "voice_processing_consent" in consent_block:
            return bool(consent_block["voice_processing_consent"])
        prefs = current_user.get("preferences")
        if isinstance(prefs, dict) and "voice_processing_consent" in prefs:
            return bool(prefs["voice_processing_consent"])
        raw_user_id = current_user.get("id")
    else:
        direct = getattr(current_user, "voice_processing_consent", None)
        if direct is not None:
            return bool(direct)
        prefs = getattr(current_user, "preferences", None)
        if prefs is not None and getattr(prefs, "voice_processing_consent", None) is not None:
            return bool(getattr(prefs, "voice_processing_consent"))
        raw_user_id = getattr(current_user, "id", None)

    if db is not None and raw_user_id is not None:
        try:
            user_uuid = raw_user_id if isinstance(raw_user_id, uuid.UUID) else uuid.UUID(str(raw_user_id))
            consent = get_user_consent(db, user_uuid)
            return can_process_voice(consent)
        except Exception:  # noqa: BLE001 - fail closed when consent cannot be verified
            return False

    return False


async def _read_bounded_upload(upload: UploadFile, max_bytes: int) -> bytes:
    """Read multipart audio upload up to max_bytes + 1 to enforce size bounds safely."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            max_mb = round(max_bytes / (1024 * 1024), 2)
            raise VoiceValidationError(
                f"Audio upload exceeds maximum allowed size of {max_mb} MB."
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/transcribe", response_model=VoiceTranscribeResponse)
async def transcribe_voice(
    file: UploadFile = File(...),
    current_user: Any = Depends(get_current_user),
    db: Any = Depends(get_db),
    voice_service: VoiceTranscriptionService = Depends(get_voice_service),
) -> VoiceTranscribeResponse:
    """Validate consent and audio upload, transcribe via Faster-Whisper, and delete temp data."""
    if not _resolve_voice_consent(current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Voice processing consent is required in user preferences.",
        )

    max_bytes = get_max_audio_upload_bytes()
    try:
        audio_bytes = await _read_bounded_upload(file, max_bytes=max_bytes)
        suffix_hint = Path(file.filename or "").suffix if file.filename else None
        result = await asyncio.to_thread(
            voice_service.transcribe_bytes,
            audio_bytes,
            suffix_hint=suffix_hint,
            max_bytes=max_bytes,
        )
    except VoiceValidationError as exc:
        code = (
            status.HTTP_413_CONTENT_TOO_LARGE
            if "exceeds maximum allowed size" in str(exc).lower()
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=str(exc)) from exc
    except VoiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    finally:
        await file.close()

    return VoiceTranscribeResponse(
        text=result["text"],
        language=result["language"],
    )
