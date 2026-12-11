"""Tests for Emotional Support Agent, Intervention Agent, catalogue, and /interventions API."""

from __future__ import annotations

import uuid
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.ai.agents import emotional_support_agent, intervention_agent
from app.ai.interventions import (
    REQUIRED_INTERVENTION_FIELDS,
    get_intervention_by_id,
    get_intervention_catalogue,
    select_interventions,
)
from app.ai.providers import LLMConfig, LLMProvider
from app.api import interventions as interventions_api


def test_intervention_catalogue_completeness_and_schema() -> None:
    catalogue = get_intervention_catalogue()
    assert len(catalogue) >= 10
    ids = [item["id"] for item in catalogue]
    assert len(ids) == len(set(ids))

    for item in catalogue:
        for field in REQUIRED_INTERVENTION_FIELDS:
            assert field in item
        assert len(item["steps"]) >= 3
        assert item["duration_minutes"] > 0
        assert isinstance(item["source"], dict)
        assert item["source"].get("url", "").startswith("https://")

    assert get_intervention_by_id("grounding-54321") is not None
    assert get_intervention_by_id("non-existent-id") is None


def test_intervention_selection_context_and_safety_override() -> None:
    sleep_sel = select_interventions(
        emotion="stress",
        message="I cannot sleep before tomorrow",
        requested_category="sleep",
    )
    assert sleep_sel["safety_override"] is False
    assert len(sleep_sel["selected"]) >= 1
    assert sleep_sel["selected"][0]["category"] == "sleep"

    empty_cat = select_interventions(requested_category="nonexistent_category")
    assert empty_cat["selected"] == []

    urgent_sel = select_interventions(
        emotion="sadness",
        message="I want to hurt myself",
        risk_level="urgent",
        requires_support=True,
    )
    assert urgent_sel["safety_override"] is True
    assert urgent_sel["selected"] == []


@pytest.mark.asyncio
async def test_emotional_support_agent_with_mocked_provider_and_rag() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": "It sounds like study deadlines are weighing on you. You might try one short 25-minute block."
                }
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = LLMProvider(
        LLMConfig(provider="ollama", model="llama3.2:3b", base_url="http://localhost:11434"),
        client=client,
    )

    def fake_rag(query: str) -> dict[str, Any]:
        return {
            "available": True,
            "error": None,
            "results": [
                {
                    "document_id": "doc-1",
                    "title": "Academic Stress Guide",
                    "source": "NIMH",
                    "source_url": "https://www.nimh.nih.gov",
                    "category": "academic_stress",
                    "chunk_text": "Use short focused blocks.",
                    "similarity": 0.88,
                }
            ],
        }

    result = await emotional_support_agent(
        {
            "message": "I am so stressed about my exam deadline.",
            "risk_level": "low",
            "requires_support": False,
            "conversation_history": [{"role": "user", "content": "Hi"}],
            "current_preferences": {"memory_enabled": True},
        },
        provider=provider,
        retrieval_fn=fake_rag,
    )
    await client.aclose()

    assert result["emotion"] == "stress"
    assert len(result["retrieved_documents"]) == 1
    assert len(result["response_sources"]) == 1
    assert result["agent_results"]["emotional_support"]["fallback_used"] is False
    assert "deadlines" in result["final_response"].lower()


@pytest.mark.asyncio
async def test_emotional_support_agent_edge_cases_and_safety_respect() -> None:
    # 1. Safety override defers without calling LLM
    safety_res = await emotional_support_agent(
        {"message": "I feel hopeless", "risk_level": "high", "requires_support": True}
    )
    assert safety_res["agent_results"]["emotional_support"]["deferred_to_safety"] is True
    assert "final_response" not in safety_res

    # 2. Empty message handling
    empty_res = await emotional_support_agent({"message": "   ", "risk_level": "low"})
    assert empty_res["emotion"] == "unknown"
    assert empty_res["agent_results"]["emotional_support"]["fallback_used"] is True

    # 3. Ambiguous message keeps emotion unknown/neutral, handles provider & retrieval failure honestly
    broken_provider = LLMProvider(LLMConfig(provider="ollama", model="", base_url="http://localhost:11434"))
    fail_res = await emotional_support_agent(
        {"message": "hmm ok?", "risk_level": "low"},
        provider=broken_provider,
        retrieval_fn=lambda q: {"available": False, "results": [], "error": "Vector database unavailable"},
    )
    assert fail_res["emotion"] == "unknown"
    assert fail_res["retrieved_documents"] == []
    assert fail_res["agent_results"]["emotional_support"]["fallback_used"] is True
    assert fail_res["agent_results"]["emotional_support"]["retrieval_available"] is False
    assert "unavailable" in fail_res["final_response"].lower()


@pytest.mark.asyncio
async def test_intervention_agent_resilience_and_no_overwrite() -> None:
    broken_provider = LLMProvider(LLMConfig(provider="ollama", model="", base_url="http://localhost:11434"))
    res = await intervention_agent(
        {
            "message": "My heart is racing and I feel anxious",
            "emotion": "anxiety",
            "risk_level": "low",
            "requires_support": False,
            "agent_results": {"risk_detection": {"signals": [], "recommended_route": "standard"}},
        },
        provider=broken_provider,
        use_llm_adaptation=True,
    )
    assert "risk_detection" in res["agent_results"]
    assert "final_response" not in res
    inv_res = res["agent_results"]["intervention"]
    assert len(inv_res["selected_interventions"]) >= 1
    assert inv_res["fallback_used"] is True  # LLM failed, catalogue still succeeded!


def test_interventions_api_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    stored_records: list[Any] = []

    class FakeInterventionRecord:
        def __init__(self, **kwargs: Any) -> None:
            for k, v in kwargs.items():
                setattr(self, k, v)

    class FakeSession:
        def add(self, obj: Any) -> None:
            stored_records.append(obj)

        def commit(self) -> None:
            pass

        def refresh(self, obj: Any) -> None:
            pass

        def rollback(self) -> None:
            pass

    monkeypatch.setattr(interventions_api, "InterventionRecord", FakeInterventionRecord)

    app = FastAPI()
    app.include_router(interventions_api.router, prefix="/api/v1")

    user_id = str(uuid.uuid4())
    app.dependency_overrides[interventions_api.get_current_user] = lambda: {"id": user_id}
    app.dependency_overrides[interventions_api.get_db] = lambda: FakeSession()

    client = TestClient(app)

    list_resp = client.get("/api/v1/interventions")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 10

    cat_resp = client.get("/api/v1/interventions?category=grounding")
    assert cat_resp.status_code == 200
    assert cat_resp.json()["interventions"][0]["id"] == "grounding-54321"

    bad_resp = client.post("/api/v1/interventions/does-not-exist/complete", json={"feedback": "Nope"})
    assert bad_resp.status_code == 404

    ok1 = client.post("/api/v1/interventions/grounding-54321/complete", json={"feedback": "Very calming"})
    assert ok1.status_code == 200
    assert ok1.json()["completed"] is True
    assert ok1.json()["intervention_id"] == "grounding-54321"

    # Repeated completion request succeeds cleanly
    ok2 = client.post("/api/v1/interventions/grounding-54321/complete", json={})
    assert ok2.status_code == 200
    assert len(stored_records) == 2
    assert str(stored_records[0].user_id) == user_id

