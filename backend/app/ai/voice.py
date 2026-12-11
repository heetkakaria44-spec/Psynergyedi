"""CPU-compatible speech-to-text processing using Faster-Whisper."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path
from typing import Any

DEFAULT_WHISPER_MODEL = "base"
DEFAULT_MAX_AUDIO_UPLOAD_MB = 10.0
DEFAULT_MAX_AUDIO_DURATION_SECONDS = 120.0

_VOICE_LOCK = threading.Lock()
_CACHED_WHISPER_MODELS: dict[str, Any] = {}
_VOICE_LOAD_ERRORS: dict[str, str] = {}

SUPPORTED_MIME_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/webm",
    "video/webm",
    "audio/ogg",
    "application/ogg",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/x-m4a",
    "audio/aac",
    "audio/flac",
}


class VoiceValidationError(ValueError):
    """Raised when uploaded audio fails size, format, integrity, or duration checks."""


class VoiceUnavailableError(RuntimeError):
    """Raised when the speech-to-text model cannot be loaded or executed."""


def get_whisper_model_name() -> str:
    env_val = os.getenv("WHISPER_MODEL")
    if env_val is not None and env_val.strip():
        return env_val.strip()
    try:
        from app.core.config import get_settings

        configured = (get_settings().whisper_model or "").strip()
        if configured:
            return configured
    except Exception:  # noqa: BLE001
        pass
    return DEFAULT_WHISPER_MODEL


def get_max_audio_upload_bytes() -> int:
    raw = os.getenv("MAX_AUDIO_UPLOAD_MB", "").strip()
    mb = DEFAULT_MAX_AUDIO_UPLOAD_MB
    if raw:
        try:
            parsed = float(raw)
            if parsed > 0:
                mb = parsed
        except ValueError:
            pass
    else:
        try:
            from app.core.config import get_settings

            mb = float(get_settings().max_audio_upload_mb)
        except Exception:  # noqa: BLE001
            pass
    return int(mb * 1024 * 1024)


def get_max_audio_duration_seconds() -> float:
    raw = os.getenv("MAX_AUDIO_DURATION_SECONDS", "").strip()
    if raw:
        try:
            parsed = float(raw)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return DEFAULT_MAX_AUDIO_DURATION_SECONDS


def detect_audio_container(header: bytes) -> str | None:
    """Inspect magic bytes to detect genuine audio container formats without trusting extensions."""
    if len(header) < 12:
        return None
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "wav"
    if header[:4] == b"OggS":
        return "ogg"
    if header[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if header[:4] == b"fLaC":
        return "flac"
    if header[4:8] == b"ftyp":
        return "mp4"
    if header[:3] == b"ID3" or (header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        return "mp3"
    return None


def validate_audio_bytes(data: bytes, *, max_bytes: int | None = None) -> str:
    """Validate non-empty audio bytes, upload size, and container magic bytes."""
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise VoiceValidationError("Audio recording is empty.")
    limit = max_bytes if max_bytes is not None else get_max_audio_upload_bytes()
    if len(data) > limit:
        max_mb = round(limit / (1024 * 1024), 2)
        raise VoiceValidationError(f"Audio upload exceeds maximum allowed size of {max_mb} MB.")

    detected = detect_audio_container(bytes(data[:64]))
    if not detected:
        raise VoiceValidationError(
            "Unsupported or unrecognised audio format. Supported containers: WAV, WebM, OGG, MP3, MP4/M4A, FLAC."
        )
    return detected


def validate_audio_file_integrity(
    file_path: Path | str,
    *,
    max_duration_seconds: float | None = None,
) -> dict[str, Any]:
    """Decode-check the audio file with PyAV to verify stream integrity and duration."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise VoiceValidationError("Audio file does not exist.")

    file_size = path.stat().st_size
    if file_size == 0:
        raise VoiceValidationError("Audio recording is empty.")

    max_bytes = get_max_audio_upload_bytes()
    if file_size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 2)
        raise VoiceValidationError(f"Audio upload exceeds maximum allowed size of {max_mb} MB.")

    with path.open("rb") as fh:
        header = fh.read(64)
    container_type = detect_audio_container(header)
    if not container_type:
        raise VoiceValidationError(
            "Unsupported or corrupted audio file header."
        )

    max_dur = (
        max_duration_seconds
        if max_duration_seconds is not None
        else get_max_audio_duration_seconds()
    )

    try:
        import av
    except ImportError as exc:
        raise VoiceUnavailableError(f"Audio decoding library (PyAV) is unavailable: {exc}") from exc

    try:
        with av.open(str(path)) as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                raise VoiceValidationError("Uploaded file contains no audio stream.")

            duration_sec: float | None = None
            if container.duration is not None:
                duration_sec = float(container.duration) / 1_000_000.0
            else:
                # Decode frames briefly to estimate duration for streams without container header duration
                sample_count = 0
                sample_rate = audio_streams[0].rate or 16000
                for frame in container.decode(audio=0):
                    sample_count += frame.samples
                if sample_count > 0 and sample_rate > 0:
                    duration_sec = sample_count / float(sample_rate)

            if duration_sec is not None and duration_sec > max_dur:
                raise VoiceValidationError(
                    f"Audio duration ({duration_sec:.1f}s) exceeds maximum allowed {max_dur:.0f}s."
                )

            return {
                "container": container_type,
                "duration_seconds": round(duration_sec, 3) if duration_sec is not None else None,
                "size_bytes": file_size,
            }
    except VoiceValidationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise VoiceValidationError(f"Audio file is corrupted or unreadable: {exc}") from exc


class VoiceTranscriptionService:
    """Lazy-loaded CPU Faster-Whisper transcription service."""

    def __init__(
        self,
        model_name: str | None = None,
        model_instance: Any | None = None,
    ) -> None:
        self.model_name = model_name or get_whisper_model_name()
        self._injected_model = model_instance

    def _get_model(self) -> Any:
        if self._injected_model is not None:
            return self._injected_model

        with _VOICE_LOCK:
            if self.model_name in _CACHED_WHISPER_MODELS:
                return _CACHED_WHISPER_MODELS[self.model_name]
            try:
                from faster_whisper import WhisperModel

                model = WhisperModel(
                    self.model_name,
                    device="cpu",
                    compute_type="int8",
                )
                _CACHED_WHISPER_MODELS[self.model_name] = model
                _VOICE_LOAD_ERRORS.pop(self.model_name, None)
                return model
            except Exception as exc:  # noqa: BLE001
                _VOICE_LOAD_ERRORS[self.model_name] = f"{type(exc).__name__}: {exc}"
                raise VoiceUnavailableError(
                    f"Speech-to-text model '{self.model_name}' unavailable: {exc}"
                ) from exc

    def is_available(self, *, attempt_load: bool = False) -> dict[str, Any]:
        """Report Faster-Whisper availability without faking readiness."""
        if self._injected_model is not None or self.model_name in _CACHED_WHISPER_MODELS:
            return {
                "available": True,
                "loaded": True,
                "model": self.model_name,
                "error": None,
            }
        if attempt_load:
            try:
                self._get_model()
                return {
                    "available": True,
                    "loaded": True,
                    "model": self.model_name,
                    "error": None,
                }
            except VoiceUnavailableError as exc:
                return {
                    "available": False,
                    "loaded": False,
                    "model": self.model_name,
                    "error": str(exc),
                }
        return {
            "available": self.model_name not in _VOICE_LOAD_ERRORS,
            "loaded": False,
            "model": self.model_name,
            "error": _VOICE_LOAD_ERRORS.get(self.model_name),
        }

    def transcribe_file(
        self,
        file_path: Path | str,
        *,
        max_duration_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Validate and transcribe an audio file cleanly."""
        meta = validate_audio_file_integrity(
            file_path,
            max_duration_seconds=max_duration_seconds,
        )
        model = self._get_model()

        try:
            segments, info = model.transcribe(
                str(file_path),
                beam_size=1,
                vad_filter=True,
            )
            text_parts = [str(seg.text).strip() for seg in segments if getattr(seg, "text", "").strip()]
            text = " ".join(text_parts).strip()
            language = str(getattr(info, "language", "") or "en")
            return {
                "text": text,
                "language": language,
                "is_silent": len(text) == 0,
                "duration_seconds": meta.get("duration_seconds"),
                "container": meta.get("container"),
                "model": self.model_name,
            }
        except VoiceValidationError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VoiceUnavailableError(f"Speech transcription failed: {exc}") from exc

    def transcribe_bytes(
        self,
        data: bytes,
        *,
        suffix_hint: str | None = None,
        max_bytes: int | None = None,
        max_duration_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Validate uploaded bytes via bounded temp file and guarantee cleanup."""
        container = validate_audio_bytes(data, max_bytes=max_bytes)
        safe_suffix = f".{container}"
        if suffix_hint and suffix_hint.startswith(".") and len(suffix_hint) <= 8:
            safe_suffix = suffix_hint.lower()

        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix="psynergy_voice_",
                suffix=safe_suffix,
                delete=False,
            ) as tmp:
                tmp.write(data)
                tmp.flush()
                tmp_path = Path(tmp.name)

            return self.transcribe_file(
                tmp_path,
                max_duration_seconds=max_duration_seconds,
            )
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass


_DEFAULT_VOICE_SERVICE: VoiceTranscriptionService | None = None


def get_voice_service() -> VoiceTranscriptionService:
    global _DEFAULT_VOICE_SERVICE
    if _DEFAULT_VOICE_SERVICE is None:
        _DEFAULT_VOICE_SERVICE = VoiceTranscriptionService()
    return _DEFAULT_VOICE_SERVICE

