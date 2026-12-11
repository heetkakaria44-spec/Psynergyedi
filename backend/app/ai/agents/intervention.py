"""Therapy and Wellness Intervention Agent for PSYNERGY AI."""

from __future__ import annotations

from typing import Any

from app.ai.interventions import select_interventions
from app.ai.prompts import build_intervention_explanation_messages, validate_wellness_response
from app.ai.providers import LLMProvider, get_llm_provider


def _extract_preferences(state: dict[str, Any]) -> dict[str, Any]:
    prefs: dict[str, Any] = {}
    user_ctx = state.get("user_context")
    if isinstance(user_ctx, dict):
        prefs.update(user_ctx)
        nested = user_ctx.get("preferences")
        if isinstance(nested, dict):
            prefs.update(nested)
        consent = user_ctx.get("consent")
        if isinstance(consent, dict):
            prefs.update(consent)
    curr_prefs = state.get("current_preferences")
    if isinstance(curr_prefs, dict):
        prefs.update(curr_prefs)
    return prefs


async def intervention_agent(
    state: dict[str, Any],
    *,
    provider: LLMProvider | None = None,
    use_llm_adaptation: bool = False,
) -> dict[str, Any]:
    """Select reviewed general wellness / CBT-inspired activities for shared state."""
    existing_results = dict(state.get("agent_results") or {})
    message = str(state.get("message") or "").strip()
    emotion = str(state.get("emotion") or "unknown").strip().lower()
    intent = str(state.get("intent") or "").strip().lower()
    risk_level = str(state.get("risk_level") or "low").strip().lower()
    requires_support = bool(state.get("requires_support", False))
    requested_category = state.get("intervention_requested")
    preferences = _extract_preferences(state)
    feedback_history = state.get("intervention_history")

    selection = select_interventions(
        emotion=emotion,
        message=message,
        intent=intent,
        requested_category=requested_category if isinstance(requested_category, str) else None,
        preferences=preferences,
        feedback_history=feedback_history if isinstance(feedback_history, list) else None,
        risk_level=risk_level,
        requires_support=requires_support,
        limit=2,
    )

    selected = selection["selected"]
    fallback_used = False
    adapted_intro: str | None = None

    if use_llm_adaptation and selected and not selection["safety_override"]:
        llm = provider or get_llm_provider()
        external_ai_consent = bool(preferences.get("external_ai_consent", False))
        msgs = build_intervention_explanation_messages(
            intervention=selected[0],
            emotion=emotion,
            user_message=message,
        )
        gen = await llm.generate(
            msgs,
            temperature=0.35,
            max_tokens=180,
            external_ai_consent=external_ai_consent,
        )
        if gen.get("success") and gen.get("text"):
            ok, _ = validate_wellness_response(gen["text"])
            if ok:
                adapted_intro = gen["text"]
            else:
                fallback_used = True
        else:
            # Reviewed catalogue content remains fully usable even when LLM fails
            fallback_used = True

    return {
        "agent_results": {
            **existing_results,
            "intervention": {
                "selected_interventions": selected,
                "reason": selection["reason"],
                "context_used": selection["context_used"],
                "safety_override": selection["safety_override"],
                "adapted_intro": adapted_intro,
                "fallback_used": fallback_used,
            },
        }
    }

