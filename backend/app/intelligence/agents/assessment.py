"""Assessment Agent — PHQ-9 and GAD-7 screening orchestration."""

from __future__ import annotations

from typing import Any

from app.intelligence.assessments import (
    AssessmentValidationError,
    get_assessment_definition,
    list_assessments,
    score_assessment,
)


def _infer_requested_assessment(state: dict[str, Any]) -> str | None:
    explicit = state.get("assessment_type")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().lower()

    message = str(state.get("message") or "").lower()
    if "phq-9" in message or "phq9" in message or "depression" in message:
        return "phq9"
    if "gad-7" in message or "gad7" in message or "anxiety" in message:
        return "gad7"
    return None


def assessment_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Process psychological screening requests or score submitted answers."""
    safe_state = state if isinstance(state, dict) else {}
    existing_results = dict(safe_state.get("agent_results") or {})

    requested_type = _infer_requested_assessment(safe_state)
    answers = safe_state.get("assessment_answers")

    if answers is not None:
        if not requested_type:
            if isinstance(answers, list) and len(answers) == 9:
                requested_type = "phq9"
            elif isinstance(answers, list) and len(answers) == 7:
                requested_type = "gad7"

        try:
            scored = score_assessment(requested_type or "", answers)
            result_payload = scored.to_dict()
            existing_results["assessment"] = result_payload
            update: dict[str, Any] = {"agent_results": existing_results}
            if scored.requires_support:
                update["requires_support"] = True
            return update
        except AssessmentValidationError as exc:
            existing_results["assessment"] = {
                "status": "validation_error",
                "assessment_type": requested_type,
                "error": str(exc),
                "requires_support": False,
                "recommendations": [],
            }
            return {"agent_results": existing_results}

    # No answers submitted: provide questionnaire definition or available list
    if requested_type in {"phq9", "gad7"}:
        definition = get_assessment_definition(requested_type)
        existing_results["assessment"] = {
            "status": "questionnaire_ready",
            "assessment_type": requested_type,
            "questionnaire": definition,
            "requires_support": False,
            "recommendations": [],
        }
        return {"agent_results": existing_results}

    existing_results["assessment"] = {
        "status": "available_assessments",
        "assessments": list_assessments(),
        "requires_support": False,
        "recommendations": [],
    }
    return {"agent_results": existing_results}
