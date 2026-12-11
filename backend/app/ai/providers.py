"""Configurable LLM provider abstraction for PSYNERGY AI.

Supports local Ollama and explicitly configured, user-consented
OpenAI-compatible providers using asynchronous HTTP requests.
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

LOCAL_PROVIDERS = {"ollama"}
EXTERNAL_PROVIDERS = {"openai", "openai_compatible", "openai-compatible"}
ALL_PROVIDERS = LOCAL_PROVIDERS | EXTERNAL_PROVIDERS

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 2


def _parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
        return value if value > 0 else default
    except ValueError:
        return default


def _is_local_host(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal"}


def _get_setting_str(env_name: str, attr_name: str, default: str = "") -> str:
    env_val = os.getenv(env_name)
    if env_val is not None:
        return env_val.strip()
    try:
        from app.core.config import get_settings

        settings = get_settings()
        val = getattr(settings, attr_name, None)
        if val is not None:
            return str(val).strip()
    except Exception:  # noqa: BLE001
        pass
    return default


@dataclass(frozen=True)
class LLMConfig:
    """Configuration for the generative AI provider."""

    provider: str = "ollama"
    model: str = ""
    api_key: str = ""
    base_url: str = ""
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES

    @classmethod
    def from_env(cls) -> "LLMConfig":
        provider = _get_setting_str("LLM_PROVIDER", "llm_provider", "ollama").lower() or "ollama"
        model = _get_setting_str("LLM_MODEL", "llm_model", "")
        api_key = _get_setting_str("LLM_API_KEY", "llm_api_key", "")
        base_url = _get_setting_str("LLM_BASE_URL", "llm_base_url", "")
        timeout_seconds = _parse_float_env("LLM_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)
        if os.getenv("LLM_TIMEOUT_SECONDS") is None:
            timeout_seconds = _parse_float_env("AI_TIMEOUT_SECONDS", timeout_seconds)

        if not base_url:
            if provider == "ollama":
                base_url = DEFAULT_OLLAMA_BASE_URL
            elif provider == "openai":
                base_url = DEFAULT_OPENAI_BASE_URL

        return cls(
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            timeout_seconds=timeout_seconds,
        )

    @property
    def is_external(self) -> bool:
        """Return True if requests leave the local host or use an external provider."""
        if self.provider in EXTERNAL_PROVIDERS:
            return True
        if self.base_url and not _is_local_host(self.base_url):
            return True
        return False


def _normalise_messages(messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Validate and normalise chat messages into role/content string pairs."""
    normalised: list[dict[str, str]] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip().lower()
        content = str(item.get("content", "")).strip()
        if role not in {"system", "user", "assistant"} or not content:
            continue
        normalised.append({"role": role, "content": content})
    return normalised


class LLMProvider:
    """Async LLM client supporting Ollama and OpenAI-compatible APIs."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config or LLMConfig.from_env()
        self._client = client

    def _validate_configuration(self, external_ai_consent: bool) -> str | None:
        if self.config.provider not in ALL_PROVIDERS:
            return f"Unsupported LLM provider: {self.config.provider}"
        if not self.config.model:
            return "LLM_MODEL is not configured."
        if not self.config.base_url:
            return "LLM_BASE_URL is not configured for the selected provider."
        if self.config.is_external:
            if not external_ai_consent:
                return "External AI provider requires explicit user consent (external_ai_consent=True)."
            if self.config.provider in EXTERNAL_PROVIDERS and not self.config.api_key:
                return "LLM_API_KEY is required for external OpenAI-compatible providers."
        return None

    def _error_result(self, error: str) -> dict[str, Any]:
        return {
            "text": "",
            "provider": self.config.provider,
            "model": self.config.model,
            "success": False,
            "fallback_used": True,
            "error": error,
        }

    async def check_availability(self, timeout: float = 3.0) -> dict[str, Any]:
        """Check whether the configured provider and model appear reachable."""
        if self.config.provider not in ALL_PROVIDERS:
            return {
                "available": False,
                "provider": self.config.provider,
                "model": self.config.model,
                "models": [],
                "reason": f"Unsupported LLM provider: {self.config.provider}",
            }

        if not self.config.base_url:
            return {
                "available": False,
                "provider": self.config.provider,
                "model": self.config.model,
                "models": [],
                "reason": "LLM_BASE_URL is not configured.",
            }

        if self.config.provider == "ollama":
            url = f"{self.config.base_url}/api/tags"
            try:
                async with self._get_client(timeout) as client:
                    response = await client.get(url)
                if response.status_code != 200:
                    return {
                        "available": False,
                        "provider": self.config.provider,
                        "model": self.config.model,
                        "models": [],
                        "reason": f"Ollama returned HTTP {response.status_code}.",
                    }
                payload = response.json()
                models = [
                    m.get("name", "")
                    for m in payload.get("models", [])
                    if isinstance(m, dict) and m.get("name")
                ]
                if not models:
                    return {
                        "available": False,
                        "provider": self.config.provider,
                        "model": self.config.model,
                        "models": [],
                        "reason": "Ollama is running but no local models are installed.",
                    }
                if self.config.model and self.config.model not in models:
                    # Allow matching model name without :latest tag
                    base_matches = any(
                        m == self.config.model or m.split(":")[0] == self.config.model
                        for m in models
                    )
                    if not base_matches:
                        return {
                            "available": False,
                            "provider": self.config.provider,
                            "model": self.config.model,
                            "models": models,
                            "reason": f"Configured Ollama model '{self.config.model}' is not installed.",
                        }
                return {
                    "available": bool(self.config.model),
                    "provider": self.config.provider,
                    "model": self.config.model,
                    "models": models,
                    "reason": None if self.config.model else "LLM_MODEL is not configured.",
                }
            except httpx.HTTPError as exc:
                return {
                    "available": False,
                    "provider": self.config.provider,
                    "model": self.config.model,
                    "models": [],
                    "reason": f"Ollama is unreachable: {type(exc).__name__}",
                }

        # External OpenAI-compatible provider: verify config presence without leaking keys
        if not self.config.model:
            return {
                "available": False,
                "provider": self.config.provider,
                "model": self.config.model,
                "models": [],
                "reason": "LLM_MODEL is not configured.",
            }
        if not self.config.api_key:
            return {
                "available": False,
                "provider": self.config.provider,
                "model": self.config.model,
                "models": [],
                "reason": "LLM_API_KEY is not configured.",
            }
        return {
            "available": True,
            "provider": self.config.provider,
            "model": self.config.model,
            "models": [self.config.model],
            "reason": None,
        }

    def _get_client(self, timeout: float) -> _ClientContext:
        return _ClientContext(self._client, timeout)

    async def generate(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.4,
        max_tokens: int = 512,
        timeout: float | None = None,
        *,
        external_ai_consent: bool = False,
    ) -> dict[str, Any]:
        """Generate a chat completion using the configured provider."""
        config_error = self._validate_configuration(external_ai_consent=external_ai_consent)
        if config_error:
            return self._error_result(config_error)

        cleaned_messages = _normalise_messages(messages)
        if not cleaned_messages:
            return self._error_result("At least one valid non-empty message is required.")

        effective_timeout = timeout if timeout and timeout > 0 else self.config.timeout_seconds
        bounded_temp = max(0.0, min(float(temperature), 1.5))
        bounded_tokens = max(16, min(int(max_tokens), 4096))

        if self.config.provider == "ollama":
            url = f"{self.config.base_url}/api/chat"
            headers = {"Content-Type": "application/json"}
            payload: dict[str, Any] = {
                "model": self.config.model,
                "messages": cleaned_messages,
                "stream": False,
                "options": {
                    "temperature": bounded_temp,
                    "num_predict": bounded_tokens,
                },
            }
        else:
            url = f"{self.config.base_url}/chat/completions"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.config.api_key}",
            }
            payload = {
                "model": self.config.model,
                "messages": cleaned_messages,
                "temperature": bounded_temp,
                "max_tokens": bounded_tokens,
            }

        last_error = "LLM request failed."
        attempts = max(1, self.config.max_retries + 1)
        for attempt in range(attempts):
            try:
                async with self._get_client(effective_timeout) as client:
                    response = await client.post(url, json=payload, headers=headers)

                if response.status_code in {400, 401, 403, 404}:
                    return self._error_result(
                        f"Provider rejected request (HTTP {response.status_code})."
                    )

                if response.status_code >= 500 or response.status_code == 429:
                    last_error = f"Provider temporary error (HTTP {response.status_code})."
                    if attempt < attempts - 1:
                        await asyncio.sleep(0.25 * (attempt + 1))
                        continue
                    return self._error_result(last_error)

                if response.status_code != 200:
                    return self._error_result(
                        f"Unexpected provider status code: HTTP {response.status_code}."
                    )

                data = response.json()
                text = self._extract_text(data)
                if not text:
                    return self._error_result("Provider returned an empty or invalid response.")

                return {
                    "text": text,
                    "provider": self.config.provider,
                    "model": self.config.model,
                    "success": True,
                    "fallback_used": False,
                    "error": None,
                }
            except httpx.TimeoutException:
                last_error = f"Provider request timed out after {effective_timeout}s."
            except httpx.HTTPError as exc:
                last_error = f"Provider connection error: {type(exc).__name__}."
            except ValueError:
                return self._error_result("Provider returned invalid JSON.")

            if attempt < attempts - 1:
                await asyncio.sleep(0.25 * (attempt + 1))

        return self._error_result(last_error)

    def _extract_text(self, data: Any) -> str:
        if not isinstance(data, dict):
            return ""
        if self.config.provider == "ollama":
            message = data.get("message")
            if isinstance(message, dict):
                return str(message.get("content", "")).strip()
            return str(data.get("response", "")).strip()

        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    return str(message.get("content", "")).strip()
                if "text" in first:
                    return str(first.get("text", "")).strip()
        return ""


class _ClientContext:
    """Async context manager that reuses an injected client or opens a scoped one."""

    def __init__(self, client: httpx.AsyncClient | None, timeout: float) -> None:
        self._injected = client
        self._timeout = timeout
        self._owned: httpx.AsyncClient | None = None

    async def __aenter__(self) -> httpx.AsyncClient:
        if self._injected is not None:
            return self._injected
        self._owned = httpx.AsyncClient(timeout=self._timeout)
        return self._owned

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._owned is not None:
            await self._owned.aclose()


def get_llm_provider(
    config: LLMConfig | None = None,
    client: httpx.AsyncClient | None = None,
) -> LLMProvider:
    """Factory for creating a configured LLMProvider instance."""
    return LLMProvider(config=config, client=client)

