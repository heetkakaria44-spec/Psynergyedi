"""Personalisation Agent — consent-aware recommendation ranking."""

from __future__ import annotations

from typing import Any

from app.intelligence.personalisation import build_personalisation_result


def personalisation_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Generate personalised, explainable wellness recommendations."""
    safe_state = state if isinstance(state, dict) else {}
    existing_results = dict(safe_state.get("agent_results") or {})

    request_context = safe_state.get("request_context") or {}
    candidates = (
        request_context.get("intervention_candidates")
        if isinstance(request_context, dict)
        else None
    )

    result = build_personalisation_result(safe_state, candidates=candidates)
    existing_results["personalisation"] = result["agent_results"]["personalisation"]

    return {
        "recommendations": result["recommendations"],
        "agent_results": existing_results,
    }
