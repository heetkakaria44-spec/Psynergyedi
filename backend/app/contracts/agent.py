"""Canonical AgentState and agent routing constants shared across all seven agents."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

AgentId = Literal[
    "emotional_support",
    "assessment",
    "behavioural_analysis",
    "voice_interaction",
    "risk_detection",
    "intervention",
    "personalisation",
]

RiskLevel = Literal["low", "moderate", "high", "urgent", "unknown"]

SafetyRoute = Literal["standard", "supportive_clarification", "safety_support"]

IntentType = Literal[
    "emotional_support",
    "assessment",
    "intervention",
    "behavioural_insight",
    "general_wellness",
    "voice_input",
    "safety_support",
]

AGENT_IDS: tuple[str, ...] = (
    "emotional_support",
    "assessment",
    "behavioural_analysis",
    "voice_interaction",
    "risk_detection",
    "intervention",
    "personalisation",
)

RISK_LEVELS: tuple[str, ...] = ("low", "moderate", "high", "urgent", "unknown")

SAFETY_ROUTES: tuple[str, ...] = (
    "standard",
    "supportive_clarification",
    "safety_support",
)

INTENTS: tuple[str, ...] = (
    "emotional_support",
    "assessment",
    "intervention",
    "behavioural_insight",
    "general_wellness",
    "voice_input",
    "safety_support",
)


class AgentState(TypedDict, total=False):
    """Canonical serialisable state shared by all seven agents and LangGraph."""

    user_id: str
    session_id: str
    message: str
    conversation_history: list[dict]
    user_context: dict
    mood_history: list[dict]
    assessment_history: list[dict]
    intent: str
    emotion: str
    risk_level: str
    requires_support: bool
    retrieved_documents: list[dict]
    recommendations: list[dict]
    agent_results: dict[str, Any]
    agents_used: list[str]
    final_response: str
    errors: list[str]

    audio_path: str
    transcription: str
    assessment_type: str
    assessment_answers: list[int]
    journal_history: list[dict]
    intervention_history: list[dict]
    current_preferences: dict
    response_sources: list[dict]
    request_context: dict
    intervention_requested: bool
