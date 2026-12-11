"""LangGraph orchestration, conditional routing, state merging, and safety-priority tests."""

from __future__ import annotations

import asyncio

import pytest

from app.contracts.agent import AgentState
from app.orchestration.graph import build_orchestration_graph
from app.orchestration.registry import AgentRegistry
from app.orchestration.routing import classify_intent


def _low_risk_agent(_state: AgentState) -> dict:
    return {
        "risk_level": "low",
        "requires_support": False,
        "agent_results": {
            "risk_detection": {
                "signals": [],
                "recommended_route": "standard",
            }
        },
    }


@pytest.mark.asyncio
async def test_standard_emotional_support_and_personalisation_routing() -> None:
    called: list[str] = []

    def emotional_support(state: AgentState) -> dict:
        called.append("emotional_support")
        return {
            "emotion": "stress",
            "retrieved_documents": [
                {
                    "document_id": "doc-1",
                    "title": "Academic Stress Guide",
                    "source": "PSYNERGY KB",
                    "excerpt": "Break tasks into small steps.",
                }
            ],
            "response_sources": [
                {
                    "document_id": "doc-1",
                    "title": "Academic Stress Guide",
                    "source": "PSYNERGY KB",
                }
            ],
            "agent_results": {
                "emotional_support": {
                    "response": "Academic pressure can feel heavy. Let's take one step at a time."
                }
            },
        }

    def personalisation(_state: AgentState) -> dict:
        called.append("personalisation")
        return {
            "recommendations": [
                {
                    "id": "rec-1",
                    "title": "5-minute breathing pause",
                    "description": "Short relaxation pause.",
                    "category": "breathing",
                    "duration_minutes": 5,
                    "reason": "Matched to academic stress check-in",
                }
            ],
            "agent_results": {"personalisation": {"adapted": True}},
        }

    def assessment(_state: AgentState) -> dict:
        called.append("assessment")
        return {"agent_results": {"assessment": {"ran": True}}}

    registry = AgentRegistry(
        overrides={
            "risk_detection": _low_risk_agent,
            "emotional_support": emotional_support,
            "personalisation": personalisation,
            "assessment": assessment,
        },
        isolated=True,
    )
    graph = build_orchestration_graph(registry)

    result = await graph.ainvoke(
        {
            "user_id": "u-1",
            "message": "I have been feeling very stressed about my exams.",
        }
    )

    assert result["intent"] == "emotional_support"
    assert result["emotion"] == "stress"
    assert result["agents_used"] == ["risk_detection", "emotional_support", "personalisation"]
    assert "assessment" not in called
    assert "voice_interaction" not in result["agents_used"]
    assert "risk_detection" in result["agent_results"]
    assert "emotional_support" in result["agent_results"]
    assert "personalisation" in result["agent_results"]
    assert len(result["recommendations"]) == 1
    assert len(result["response_sources"]) == 1
    assert "Academic pressure can feel heavy" in result["final_response"]


@pytest.mark.asyncio
async def test_intent_routes_assessment_intervention_and_behavioural_selectively() -> None:
    def assessment(_state: AgentState) -> dict:
        return {"agent_results": {"assessment": {"response": "Here is the PHQ-9 check-in."}}}

    def intervention(_state: AgentState) -> dict:
        return {"agent_results": {"intervention": {"response": "Try the 4-7-8 breathing exercise."}}}

    def behavioural(_state: AgentState) -> dict:
        return {"agent_results": {"behavioural_analysis": {"summary": "Mood averaged 3.4 this week."}}}

    def emotional(_state: AgentState) -> dict:
        return {"agent_results": {"emotional_support": {"response": "I'm here to help review that."}}}

    registry = AgentRegistry(
        overrides={
            "risk_detection": _low_risk_agent,
            "assessment": assessment,
            "intervention": intervention,
            "behavioural_analysis": behavioural,
            "emotional_support": emotional,
        },
        isolated=True,
    )
    graph = build_orchestration_graph(registry)

    res_assess = await graph.ainvoke({"message": "Can I take the PHQ-9 assessment?"})
    assert res_assess["intent"] == "assessment"
    assert "assessment" in res_assess["agents_used"]
    assert "intervention" not in res_assess["agents_used"]

    res_interv = await graph.ainvoke({"message": "Please guide me through a grounding exercise."})
    assert res_interv["intent"] == "intervention"
    assert "intervention" in res_interv["agents_used"]
    assert "assessment" not in res_interv["agents_used"]

    res_behav = await graph.ainvoke({"message": "Show me my mood trend and weekly summary."})
    assert res_behav["intent"] == "behavioural_insight"
    assert "behavioural_analysis" in res_behav["agents_used"]

    # Plain text must never falsely classify as voice_input
    assert classify_intent({"message": "Hello there"}) == "general_wellness"


@pytest.mark.asyncio
async def test_safety_routing_priority_and_override() -> None:
    emotional_called = False

    def urgent_risk(_state: AgentState) -> dict:
        return {
            "risk_level": "urgent",
            "requires_support": True,
            "agent_results": {
                "risk_detection": {
                    "signals": ["self_harm_expression"],
                    "recommended_route": "safety_support",
                }
            },
        }

    def emotional_support(_state: AgentState) -> dict:
        nonlocal emotional_called
        emotional_called = True
        return {"agent_results": {"emotional_support": {"response": "Routine reply"}}}

    registry = AgentRegistry(
        overrides={
            "risk_detection": urgent_risk,
            "emotional_support": emotional_support,
        },
        isolated=True,
    )
    graph = build_orchestration_graph(registry)

    result = await graph.ainvoke(
        {
            "message": "Synthetic safety test: I feel like hurting myself.",
            "recommendations": [{"id": "old", "title": "Routine", "description": "Routine"}],
        }
    )

    assert emotional_called is False
    assert result["risk_level"] == "urgent"
    assert result["requires_support"] is True
    assert result["agents_used"] == ["risk_detection"]
    assert result["recommendations"] == []
    assert "988" in result["final_response"]
    assert "cannot provide crisis intervention" in result["final_response"].lower()


@pytest.mark.asyncio
async def test_clarification_route_and_failed_risk_agent_conservative_fallback() -> None:
    def moderate_clarify(_state: AgentState) -> dict:
        return {
            "risk_level": "moderate",
            "requires_support": True,
            "agent_results": {
                "risk_detection": {
                    "signals": ["ambiguous_distress"],
                    "recommended_route": "supportive_clarification",
                    "needs_clarification": True,
                }
            },
        }

    graph_clarify = build_orchestration_graph(
        AgentRegistry(overrides={"risk_detection": moderate_clarify}, isolated=True)
    )
    clarify_res = await graph_clarify.ainvoke({"message": "Everything feels pointless today."})
    assert clarify_res["risk_level"] == "moderate"
    assert "Are you feeling safe right now" in clarify_res["final_response"]

    # Risk agent raising exception must conservatively route to safety_support (unknown risk)
    def broken_risk(_state: AgentState) -> dict:
        raise RuntimeError("Simulated safety failure")

    graph_broken = build_orchestration_graph(
        AgentRegistry(overrides={"risk_detection": broken_risk}, isolated=True)
    )
    broken_res = await graph_broken.ainvoke({"message": "Hello"})
    assert broken_res["risk_level"] == "unknown"
    assert broken_res["requires_support"] is True
    assert "risk_detection" not in broken_res["agents_used"]
    assert "temporarily unavailable" in broken_res["final_response"].lower()
    assert len(broken_res["errors"]) >= 1

    # Missing risk agent in an isolated registry must also conservatively route
    graph_missing = build_orchestration_graph(AgentRegistry(overrides={}, isolated=True))
    missing_res = await graph_missing.ainvoke({"message": "Hello"})
    assert missing_res["risk_level"] == "unknown"
    assert missing_res["requires_support"] is True
    assert missing_res["agents_used"] == []


@pytest.mark.asyncio
async def test_agent_timeout_and_final_safety_validation_blocks_clinical_claims() -> None:
    async def slow_emotional(_state: AgentState) -> dict:
        await asyncio.sleep(0.3)
        return {"agent_results": {"emotional_support": {"response": "Too late"}}}

    registry_timeout = AgentRegistry(
        overrides={
            "risk_detection": _low_risk_agent,
            "emotional_support": slow_emotional,
        },
        timeout_seconds=0.05,
        isolated=True,
    )
    graph_timeout = build_orchestration_graph(registry_timeout)
    timeout_res = await graph_timeout.ainvoke({"message": "I am stressed"})
    assert "emotional_support" not in timeout_res["agents_used"]
    assert any("timed out" in err for err in timeout_res["errors"])
    assert timeout_res["request_context"]["fallback_used"] is True

    # Final safety validator blocks prohibited diagnostic / emergency claims
    def bad_claim_agent(_state: AgentState) -> dict:
        return {
            "agent_results": {
                "emotional_support": {
                    "response": "I diagnose you with major depressive disorder and I have called 911."
                }
            }
        }

    graph_unsafe_output = build_orchestration_graph(
        AgentRegistry(
            overrides={
                "risk_detection": _low_risk_agent,
                "emotional_support": bad_claim_agent,
            },
            isolated=True,
        )
    )
    safe_res = await graph_unsafe_output.ainvoke({"message": "I feel down"})
    assert "I diagnose you" not in safe_res["final_response"]
    assert "called 911" not in safe_res["final_response"]
    assert safe_res["request_context"].get("safety_validation_triggered") is True
