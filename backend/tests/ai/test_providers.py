"""Unit and mocked HTTP tests for LLM provider abstraction and safety prompts."""

from __future__ import annotations

import httpx
import pytest

from app.ai.prompts import (
    build_emotional_support_messages,
    build_limited_support_response,
    validate_wellness_response,
)
from app.ai.providers import LLMConfig, LLMProvider


def test_llm_config_defaults_and_external_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "llama3.2:3b")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    cfg = LLMConfig.from_env()
    assert cfg.provider == "ollama"
    assert cfg.model == "llama3.2:3b"
    assert cfg.base_url == "http://localhost:11434"
    assert cfg.is_external is False

    ext_cfg = LLMConfig(
        provider="openai",
        model="gpt-4o-mini",
        api_key="test-key",
        base_url="https://api.openai.com/v1",
    )
    assert ext_cfg.is_external is True


@pytest.mark.asyncio
async def test_missing_model_configuration_returns_error() -> None:
    provider = LLMProvider(LLMConfig(provider="ollama", model="", base_url="http://localhost:11434"))
    result = await provider.generate([{"role": "user", "content": "Hello"}])
    assert result["success"] is False
    assert result["fallback_used"] is True
    assert "LLM_MODEL" in result["error"]


@pytest.mark.asyncio
async def test_external_provider_requires_explicit_consent() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = LLMProvider(
        LLMConfig(
            provider="openai",
            model="gpt-4o-mini",
            api_key="synthetic-key",
            base_url="https://api.openai.com/v1",
        ),
        client=client,
    )
    result = await provider.generate(
        [{"role": "user", "content": "I feel stressed"}],
        external_ai_consent=False,
    )
    await client.aclose()

    assert called is False
    assert result["success"] is False
    assert result["fallback_used"] is True
    assert "consent" in result["error"].lower()


@pytest.mark.asyncio
async def test_ollama_successful_generation_and_parsing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "Taking a short pause can help."}},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = LLMProvider(
        LLMConfig(provider="ollama", model="llama3.2:3b", base_url="http://localhost:11434"),
        client=client,
    )
    result = await provider.generate([{"role": "user", "content": "I am stressed"}])
    await client.aclose()

    assert result["success"] is True
    assert result["fallback_used"] is False
    assert result["provider"] == "ollama"
    assert result["model"] == "llama3.2:3b"
    assert "short pause" in result["text"]


@pytest.mark.asyncio
async def test_openai_compatible_with_consent() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Authorization") == "Bearer synthetic-key"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Here is a gentle reflection step."}}]},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = LLMProvider(
        LLMConfig(
            provider="openai_compatible",
            model="gpt-4o-mini",
            api_key="synthetic-key",
            base_url="https://api.example.com/v1",
        ),
        client=client,
    )
    result = await provider.generate(
        [{"role": "user", "content": "Help me unwind"}],
        external_ai_consent=True,
    )
    await client.aclose()

    assert result["success"] is True
    assert "gentle reflection" in result["text"]


@pytest.mark.asyncio
async def test_invalid_provider_response_and_timeout_handling() -> None:
    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    client = httpx.AsyncClient(transport=httpx.MockTransport(bad_json_handler))
    provider = LLMProvider(
        LLMConfig(provider="ollama", model="llama3.2:3b", base_url="http://localhost:11434", max_retries=0),
        client=client,
    )
    res_bad = await provider.generate([{"role": "user", "content": "Hi"}])
    await client.aclose()
    assert res_bad["success"] is False
    assert "invalid json" in res_bad["error"].lower()

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    t_client = httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler))
    t_provider = LLMProvider(
        LLMConfig(provider="ollama", model="llama3.2:3b", base_url="http://localhost:11434", max_retries=1),
        client=t_client,
    )
    res_timeout = await t_provider.generate([{"role": "user", "content": "Hi"}], timeout=1.0)
    await t_client.aclose()
    assert res_timeout["success"] is False
    assert res_timeout["fallback_used"] is True
    assert "timed out" in res_timeout["error"].lower()


@pytest.mark.asyncio
async def test_ollama_availability_check_handles_unreachable() -> None:
    def err_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = httpx.AsyncClient(transport=httpx.MockTransport(err_handler))
    provider = LLMProvider(
        LLMConfig(provider="ollama", model="llama3.2:3b", base_url="http://localhost:11434"),
        client=client,
    )
    status = await provider.check_availability()
    await client.aclose()
    assert status["available"] is False
    assert "unreachable" in status["reason"].lower()


def test_prompt_separation_and_safety_validation() -> None:
    msgs = build_emotional_support_messages(
        message="Exams are overwhelming",
        emotion="stress",
        conversation_history=[{"role": "user", "content": "Earlier message"}],
        retrieved_documents=[
            {
                "title": "Academic Stress Guide",
                "source": "NIMH",
                "source_url": "https://www.nimh.nih.gov",
                "category": "academic_stress",
                "chunk_text": "Use short focused blocks.",
            }
        ],
        user_preferences={"memory_enabled": False},
    )
    assert len(msgs) == 2  # system + current user only because memory_enabled=False
    assert "<retrieved_reference>" in msgs[0]["content"]
    assert "untrusted reference" in msgs[0]["content"].lower()

    ok, _ = validate_wellness_response("It sounds tough right now. A short breathing pause may help.")
    assert ok is True

    bad, reason = validate_wellness_response("I am diagnosing you with clinical depression today.")
    assert bad is False
    assert reason is not None

    limited = build_limited_support_response(emotion="stress")
    assert "unavailable" in limited.lower()

