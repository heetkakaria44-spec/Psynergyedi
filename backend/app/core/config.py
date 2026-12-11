"""Environment-based configuration for PSYNERGY AI."""

from __future__ import annotations

import secrets
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

_INSECURE_SECRET_VALUES = {
    "",
    "changeme",
    "secret",
    "replace-with-a-long-random-secret-key-before-running",
    "dev-only-change-me-use-long-random-secret",
}

_EPHEMERAL_DEV_SECRET: str | None = None


def _get_ephemeral_dev_secret() -> str:
    """Return a per-process ephemeral secret when SECRET_KEY is unset in non-prod."""
    global _EPHEMERAL_DEV_SECRET
    if _EPHEMERAL_DEV_SECRET is None:
        _EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)
    return _EPHEMERAL_DEV_SECRET


class Settings(BaseSettings):
    """Central settings object loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV_FILE), str(_BACKEND_ENV_FILE)),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PSYNERGY AI"
    app_version: str = "0.1.0"
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = Field(default="")

    # Security / JWT
    secret_key: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60, ge=1, le=10080)
    login_rate_limit_max_attempts: int = Field(default=10, ge=1)
    login_rate_limit_window_seconds: int = Field(default=300, ge=10)

    # AI / LLM / RAG / Voice
    llm_provider: str = Field(default="ollama")
    llm_model: str = Field(default="")
    llm_api_key: str = Field(default="")
    llm_base_url: str = Field(default="")
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2")
    whisper_model: str = Field(default="base")
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_similarity_threshold: float = Field(default=0.25, ge=0.0, le=1.0)

    # Limits & Timeouts
    llm_timeout_seconds: float = Field(default=60.0, gt=0.0)
    ai_timeout_seconds: float = Field(default=45.0, gt=0.0)
    agent_timeout_seconds: float = Field(default=15.0, gt=0.0)
    max_audio_upload_mb: int = Field(default=10, ge=1, le=100)
    max_audio_duration_seconds: float = Field(default=120.0, gt=0.0)
    max_chat_message_length: int = Field(default=4000, ge=100, le=20000)

    # CORS & Frontend
    cors_origins: str | list[str] = Field(default="http://localhost:5173")
    vite_api_base_url: str = Field(default="http://localhost:8000/api/v1")

    @field_validator("app_env")
    @classmethod
    def _normalise_app_env(cls, value: str) -> str:
        normalised = value.strip().lower()
        allowed = {"development", "test", "staging", "production"}
        if normalised not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}")
        return normalised

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str] | str:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return ["http://localhost:5173"]

    @property
    def cors_origins_list(self) -> list[str]:
        if isinstance(self.cors_origins, list):
            return self.cors_origins
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @model_validator(mode="after")
    def _validate_security_and_environment(self) -> "Settings":
        is_prod_like = self.app_env in {"production", "staging"}
        secret = (self.secret_key or "").strip()

        if is_prod_like:
            if secret in _INSECURE_SECRET_VALUES or len(secret) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a strong random value (>= 32 chars) in staging/production."
                )
            if not (self.database_url or "").strip():
                raise ValueError("DATABASE_URL must be configured in staging/production.")
            if "*" in self.cors_origins_list:
                raise ValueError("Wildcard CORS origins are not permitted in staging/production.")
        else:
            if not secret:
                warnings.warn(
                    "SECRET_KEY is not set; using an ephemeral per-process development secret.",
                    RuntimeWarning,
                    stacklevel=2,
                )
                self.secret_key = _get_ephemeral_dev_secret()
            elif secret in _INSECURE_SECRET_VALUES:
                warnings.warn(
                    "Placeholder SECRET_KEY detected in non-production environment; do not use in production.",
                    RuntimeWarning,
                    stacklevel=2,
                )

        return self

    def safe_summary(self) -> dict[str, Any]:
        """Return non-sensitive configuration metadata for diagnostics."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "app_env": self.app_env,
            "database_configured": bool((self.database_url or "").strip()),
            "llm_provider": self.llm_provider,
            "llm_model_configured": bool((self.llm_model or "").strip()),
            "embedding_model": self.embedding_model,
            "whisper_model": self.whisper_model,
            "cors_origins": self.cors_origins_list,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
