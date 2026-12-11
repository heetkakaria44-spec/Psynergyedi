"""Risk Detection Agent — contextual safety-routing signal generator."""

from __future__ import annotations

from typing import Any

from app.intelligence.risk import evaluate_risk


def risk_detection_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Evaluate operational safety signals from message, history, and PHQ-9 context."""
    safe_state = state if isinstance(state, dict) else {}
    existing_results = dict(safe_state.get("agent_results") or {})

    evaluation = evaluate_risk(
        message=safe_state.get("message"),
        conversation_history=safe_state.get("conversation_history"),
        assessment_history=safe_state.get("assessment_history"),
        assessment_answers=safe_state.get("assessment_answers"),
    )

    update = evaluation.to_agent_update()
    existing_results["risk_detection"] = update["agent_results"]["risk_detection"]
    update["agent_results"] = existing_results
    return update
