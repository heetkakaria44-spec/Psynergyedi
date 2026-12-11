"""Consent-aware personalisation service."""

from __future__ import annotations

from typing import Any

from app.intelligence.recommendations import (
    load_intervention_candidates,
    rank_recommendations,
)


def build_personalisation_result(
    state: dict[str, Any],
    candidates: list[dict[str, Any]] | None = None,
    limit: int = 3,
) -> dict[str, Any]:
    """Produce consent-respecting personalised recommendations from AgentState."""
    risk_level = str(state.get("risk_level") or "low").lower()
    if risk_level in {"high", "urgent"}:
        return {
            "recommendations": [],
            "agent_results": {
                "personalisation": {
                    "recommendations_count": 0,
                    "context_used": ["safety_override"],
                    "limitations": [
                        "Standard activity recommendations suppressed because safety-support routing is active."
                    ],
                }
            },
        }

    preferences = state.get("current_preferences") or {}
    user_context = state.get("user_context") or {}
    if not isinstance(preferences, dict):
        preferences = {}
    if not isinstance(user_context, dict):
        user_context = {}

    consent = user_context.get("consent") or {}
    if not isinstance(consent, dict):
        consent = {}

    # Missing consent must never be interpreted as permission.
    memory_enabled = bool(
        consent.get(
            "memory_enabled",
            preferences.get("memory_enabled", user_context.get("memory_enabled", False)),
        )
    )
    preferred_categories = list(
        preferences.get("preferred_interventions")
        or preferences.get("preferred_categories")
        or []
    )
    wellness_goals = list(preferences.get("wellness_goals") or [])

    emotion = state.get("emotion")
    intent = state.get("intent")

    recent_mood: float | None = None
    recent_stress: float | None = None
    feedback_history: list[dict[str, Any]] = []
    recently_suggested_ids: list[str] = []
    context_used: list[str] = []
    limitations: list[str] = []

    if preferred_categories or wellness_goals:
        context_used.append("explicit_preferences")
    if emotion:
        context_used.append("current_emotion")
    if intent:
        context_used.append("current_intent")

    if memory_enabled:
        mood_history = state.get("mood_history") or []
        if isinstance(mood_history, list) and mood_history:
            latest = mood_history[-1]
            if isinstance(latest, dict):
                raw_mood = latest.get("score") if latest.get("score") is not None else latest.get("mood_score")
                raw_stress = latest.get("stress_level")
                if isinstance(raw_mood, (int, float)) and not isinstance(raw_mood, bool):
                    recent_mood = float(raw_mood)
                if isinstance(raw_stress, (int, float)) and not isinstance(raw_stress, bool):
                    recent_stress = float(raw_stress)
                context_used.append("recent_mood_history")

        raw_feedback = preferences.get("recommendation_feedback") or user_context.get(
            "recommendation_feedback"
        )
        if isinstance(raw_feedback, list) and raw_feedback:
            feedback_history = raw_feedback
            context_used.append("recommendation_feedback")

        raw_recent_ids = user_context.get("recently_suggested_ids")
        if isinstance(raw_recent_ids, list):
            recently_suggested_ids = [str(i) for i in raw_recent_ids]
    else:
        limitations.append("Historical memory is disabled; only current-turn context and explicit preferences were used.")

    resolved_candidates = candidates
    if resolved_candidates is None:
        agent_results = state.get("agent_results") or {}
        intervention_res = agent_results.get("intervention") if isinstance(agent_results, dict) else None
        selected = (
            intervention_res.get("selected_interventions")
            if isinstance(intervention_res, dict)
            else None
        )
        if isinstance(selected, list) and selected:
            resolved_candidates = selected
            context_used.append("intervention_agent_selection")
        else:
            loaded_candidates, catalogue_integrated = load_intervention_candidates()
            resolved_candidates = loaded_candidates
            if not catalogue_integrated:
                limitations.append(
                    "Atharva intervention catalogue (app.ai.interventions) is not yet integrated; using fallback candidates."
                )

    ranked = rank_recommendations(
        candidates=resolved_candidates,
        emotion=emotion if isinstance(emotion, str) else None,
        intent=intent if isinstance(intent, str) else None,
        preferred_categories=preferred_categories,
        wellness_goals=wellness_goals,
        recent_mood=recent_mood,
        recent_stress=recent_stress,
        feedback_history=feedback_history,
        recently_suggested_ids=recently_suggested_ids,
        limit=limit,
    )

    if not ranked:
        limitations.append("No eligible intervention candidates were available to rank.")

    return {
        "recommendations": ranked,
        "agent_results": {
            "personalisation": {
                "recommendations_count": len(ranked),
                "context_used": context_used,
                "limitations": limitations,
            }
        },
    }
