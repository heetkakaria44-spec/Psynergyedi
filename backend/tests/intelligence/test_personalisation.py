"""Unit tests for recommendation ranking and Personalisation Agent."""

from __future__ import annotations

from app.intelligence.agents import personalisation_agent
from app.intelligence.recommendations import rank_recommendations


def test_new_user_without_history():
    res = personalisation_agent({"emotion": "stressed", "current_preferences": {}})
    recs = res["recommendations"]
    assert len(recs) == 3
    assert all("reason" in r and r["reason"] for r in recs)


def test_explicit_preferences_prioritised():
    recs = rank_recommendations(
        preferred_categories=["mindfulness"],
        wellness_goals=["sleep"],
        limit=3,
    )
    categories = [r["category"] for r in recs]
    assert "mindfulness" in categories
    assert "sleep_routine" in categories


def test_feedback_affects_ranking():
    fb = [
        {"id": "breathing-box-4444", "category": "breathing", "helpful": False},
        {"id": "grounding-54321", "category": "grounding", "helpful": True},
    ]
    recs = rank_recommendations(
        emotion="anxiety",
        feedback_history=fb,
        limit=2,
    )
    assert recs[0]["id"] == "grounding-54321"


def test_diversity_and_repetition_reduction():
    recs = rank_recommendations(
        recently_suggested_ids=["breathing-box-4444"],
        limit=3,
    )
    categories = [r["category"] for r in recs]
    assert len(categories) == len(set(categories))
    assert recs[0]["id"] != "breathing-box-4444"


def test_disabled_memory_and_safety_override():
    disabled_mem = personalisation_agent(
        {
            "emotion": "stressed",
            "mood_history": [{"score": 1, "stress_level": 5}],
            "current_preferences": {"memory_enabled": False},
        }
    )
    meta = disabled_mem["agent_results"]["personalisation"]
    assert "recent_mood_history" not in meta["context_used"]
    assert any("disabled" in lim.lower() for lim in meta["limitations"])

    safety = personalisation_agent(
        {
            "risk_level": "urgent",
            "emotion": "distressed",
        }
    )
    assert safety["recommendations"] == []
    assert "safety_override" in safety["agent_results"]["personalisation"]["context_used"]


def test_empty_catalogue():
    assert rank_recommendations(candidates=[]) == []


def test_missing_consent_defaults_memory_to_false():
    res = personalisation_agent(
        {
            "emotion": "stressed",
            "mood_history": [{"score": 1, "stress_level": 5}],
            "current_preferences": {"preferred_interventions": ["breathing"]},
            "user_context": {"consent": {}},
        }
    )
    meta = res["agent_results"]["personalisation"]
    assert "recent_mood_history" not in meta["context_used"]
    assert "explicit_preferences" in meta["context_used"]


def test_consumes_intervention_agent_selection_and_registry_discovery():
    res = personalisation_agent(
        {
            "emotion": "anxious",
            "agent_results": {
                "intervention": {
                    "selected_interventions": [
                        {
                            "id": "grounding-54321",
                            "title": "5-4-3-2-1 Sensory Grounding",
                            "description": "Grounding exercise",
                            "category": "grounding",
                            "duration_minutes": 5,
                        }
                    ]
                }
            },
        }
    )
    assert len(res["recommendations"]) == 1
    assert res["recommendations"][0]["intervention_id"] == "grounding-54321"
    assert "intervention_agent_selection" in res["agent_results"]["personalisation"]["context_used"]

    from app.orchestration.registry import AgentRegistry

    status_map = AgentRegistry().get_status()
    for agent_id in ("assessment", "behavioural_analysis", "risk_detection", "personalisation"):
        assert status_map[agent_id]["available"] is True
