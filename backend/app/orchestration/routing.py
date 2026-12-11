"""Explainable intent classification and conditional LangGraph routing logic."""

from __future__ import annotations

from app.contracts.agent import INTENTS, AgentState

_INTERVENTION_KEYWORDS = (
    "breathing",
    "breathe",
    "grounding",
    "5-4-3-2-1",
    "mindfulness",
    "meditation",
    "relaxation exercise",
    "guided exercise",
    "cbt exercise",
    "coping exercise",
    "calm down",
    "intervention",
)

_ASSESSMENT_KEYWORDS = (
    "phq-9",
    "phq9",
    "gad-7",
    "gad7",
    "screening",
    "questionnaire",
    "assessment",
    "depression test",
    "anxiety test",
)

_BEHAVIOURAL_KEYWORDS = (
    "mood trend",
    "mood pattern",
    "behaviour",
    "behavior",
    "analytics",
    "weekly summary",
    "weekly insight",
    "sleep pattern",
    "stress pattern",
    "how have i been",
    "my trends",
)

_EMOTIONAL_KEYWORDS = (
    "stress",
    "stressed",
    "anxious",
    "anxiety",
    "sad",
    "overwhelmed",
    "lonely",
    "tired",
    "worried",
    "burnout",
    "exam",
    "academic",
    "upset",
    "depressed",
    "panic",
)


def classify_intent(state: AgentState) -> str:
    """Classify conversational intent using structured request context and keyword rules."""
    req_ctx = state.get("request_context") or {}
    explicit_intent = req_ctx.get("intent")
    if isinstance(explicit_intent, str) and explicit_intent in INTENTS:
        return explicit_intent

    if state.get("audio_path") and req_ctx.get("voice_transcription_needed"):
        return "voice_input"

    if state.get("assessment_type") or state.get("assessment_answers"):
        return "assessment"

    if state.get("intervention_requested"):
        return "intervention"

    text = (state.get("message") or "").lower()

    if any(kw in text for kw in _ASSESSMENT_KEYWORDS):
        return "assessment"
    if any(kw in text for kw in _INTERVENTION_KEYWORDS):
        return "intervention"
    if any(kw in text for kw in _BEHAVIOURAL_KEYWORDS):
        return "behavioural_insight"
    if any(kw in text for kw in _EMOTIONAL_KEYWORDS):
        return "emotional_support"
    return "general_wellness"


def evaluate_safety_route(state: AgentState) -> str:
    """Determine priority safety routing after Risk Detection Agent execution."""
    agents_used = state.get("agents_used") or []
    agent_results = state.get("agent_results") or {}
    risk_result = agent_results.get("risk_detection") or {}

    # Conservative fallback if risk_detection failed or did not execute
    if "risk_detection" not in agents_used or risk_result.get("error"):
        return "safety_support"

    risk_level = (state.get("risk_level") or "unknown").lower()
    requires_support = bool(state.get("requires_support", False))
    recommended_route = (risk_result.get("recommended_route") or "").lower()
    needs_clarification = bool(risk_result.get("needs_clarification", False))

    if risk_level in {"high", "urgent", "unknown"} or recommended_route == "safety_support":
        return "safety_support"

    if (
        recommended_route == "supportive_clarification"
        or needs_clarification
        or (requires_support and risk_level == "moderate")
    ):
        return "supportive_clarification"

    return "standard"


def select_specialised_agents(state: AgentState) -> list[str]:
    """Select only the relevant specialised agents for the classified intent."""
    intent = state.get("intent") or "general_wellness"
    text = (state.get("message") or "").lower()

    if intent == "assessment":
        return ["assessment", "emotional_support"]

    if intent == "intervention":
        agents = ["intervention"]
        if any(kw in text for kw in _EMOTIONAL_KEYWORDS):
            agents.append("emotional_support")
        return agents

    if intent == "behavioural_insight":
        return ["behavioural_analysis", "emotional_support"]

    if intent == "voice_input" and state.get("audio_path"):
        return ["voice_interaction", "emotional_support"]

    # emotional_support or general_wellness
    return ["emotional_support"]
