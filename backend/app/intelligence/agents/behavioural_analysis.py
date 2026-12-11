"""Behavioural Analysis Agent — statistical, temporal, and pattern insights."""

from __future__ import annotations

from typing import Any

from app.intelligence.behaviour import generate_behavioural_analysis


def behavioural_analysis_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Analyse authorised mood, assessment, intervention, and journal history."""
    safe_state = state if isinstance(state, dict) else {}
    existing_results = dict(safe_state.get("agent_results") or {})

    preferences = safe_state.get("current_preferences") or {}
    user_context = safe_state.get("user_context") or {}
    if not isinstance(preferences, dict):
        preferences = {}
    if not isinstance(user_context, dict):
        user_context = {}

    consent = user_context.get("consent") or {}
    if not isinstance(consent, dict):
        consent = {}

    journal_consent = bool(
        consent.get(
            "journal_analysis_enabled",
            preferences.get(
                "journal_analysis_enabled",
                preferences.get("journal_analysis_consent", False),
            ),
        )
    )

    analysis = generate_behavioural_analysis(
        mood_history=safe_state.get("mood_history") or [],
        assessment_history=safe_state.get("assessment_history") or [],
        journal_history=safe_state.get("journal_history") or [],
        intervention_history=safe_state.get("intervention_history") or [],
        journal_consent=journal_consent,
    )

    existing_results["behavioural_analysis"] = {
        "summary": analysis["summary"],
        "observations_count": analysis["observations_count"],
        "mood_trend": analysis["mood_trend"],
        "average_mood": analysis["average_mood"],
        "average_stress": analysis["average_stress"],
        "average_sleep_hours": analysis["average_sleep_hours"],
        "emotion_distribution": analysis["emotion_distribution"],
        "patterns": analysis["patterns"],
        "associations": analysis["associations"],
        "insights": analysis["insights"],
        "limitations": analysis["limitations"],
    }
    return {"agent_results": existing_results}
