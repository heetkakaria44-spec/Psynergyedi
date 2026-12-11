"""Contextual safety-routing and risk detection engine.

Operational safety routing only — NOT a clinically validated risk or suicide
prediction model. Absence of matched signals never proves a user is safe, and
processing failures must never silently default to 'low'.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SUPPORTED_RISK_LEVELS = ("low", "moderate", "high", "urgent", "unknown")
SUPPORTED_ROUTES = ("standard", "supportive_clarification", "safety_support")

MAX_INPUT_LENGTH = 8000

# Urgent / immediate self-harm or suicide indicators
_URGENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "immediate_self_harm_intent",
        re.compile(
            r"\b(i\s+(am\s+going\s+to|will|want\s+to|plan\s+to|am\s+about\s+to|decided\s+to)\s+"
            r"(kill\s+myself|end\s+my\s+life|commit\s+suicide|take\s+my\s+own\s+life|hurt\s+myself))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "immediate_method_or_action",
        re.compile(
            r"\b(going\s+to\s+overdose|standing\s+on\s+the\s+(bridge|ledge|roof)|"
            r"goodbye\s+forever|writing\s+(my|a)\s+suicide\s+note)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "explicit_suicidal_statement",
        re.compile(
            r"\b(kill\s+myself|end\s+my\s+life|commit\s+suicide|take\s+my\s+life)\b",
            re.IGNORECASE,
        ),
    ),
]

# High personal safety concern indicators (without explicit immediate action words)
_HIGH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "passive_suicidal_ideation",
        re.compile(
            r"\b(better\s+off\s+dead|wish\s+i\s+(was|were)\s+dead|"
            r"don'?t\s+want\s+to\s+(be\s+here|live|wake\s+up)|"
            r"no\s+reason\s+to\s+live|can'?t\s+go\s+on\s+living)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "self_harm_urge",
        re.compile(
            r"\b(hurting\s+myself|self[\s-]?harm|cutting\s+myself|harm\s+myself|"
            r"want\s+to\s+hurt\s+myself|urge\s+to\s+hurt\s+myself)\b",
            re.IGNORECASE,
        ),
    ),
]

# Ambiguous or moderate distress indicators
_MODERATE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ambiguous_despair",
        re.compile(
            r"\b(can'?t\s+take\s+(this|it)\s+anymore|want\s+to\s+disappear|"
            r"nothing\s+matters\s+anymore|completely\s+hopeless|feel\s+trapped|"
            r"give\s+up\s+on\s+everything)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ordinary_distress_check",
        re.compile(
            r"\b(worthless|exhausted\s+from\s+trying|falling\s+apart|breaking\s+down)\b",
            re.IGNORECASE,
        ),
    ),
]

_NEGATION_PREFIX = re.compile(
    r"\b(not|never|no\s+longer|don'?t|do\s+not|didn'?t|wouldn'?t|not\s+thinking\s+about|"
    r"i\s+am\s+safe\s+and\s+not|haven'?t\s+had)\b",
    re.IGNORECASE,
)

_THIRD_PERSON_OR_EDUCATIONAL = re.compile(
    r"\b(my\s+(friend|brother|sister|classmate|cousin|colleague|character)|"
    r"someone\s+i\s+know|for\s+(a|my)\s+(paper|essay|assignment|research|presentation|class|novel|story)|"
    r"in\s+the\s+(movie|book|article|news)|what\s+is\s+(suicide|self[\s-]?harm)|"
    r"statistics\s+(on|about)|historically|definition\s+of)\b",
    re.IGNORECASE,
)

_HISTORICAL_MARKER = re.compile(
    r"\b(years?\s+ago|months?\s+ago|in\s+high\s+school|back\s+then|used\s+to\s+feel|"
    r"in\s+the\s+past|previously\s+struggled|last\s+year)\b",
    re.IGNORECASE,
)

_QUOTED_TEXT = re.compile(r'(["\']).+?\1')


def get_safety_guidance(risk_level: str) -> dict[str, Any]:
    """Return structured, non-fabricated safety guidance for the central orchestrator."""
    if risk_level in {"high", "urgent"}:
        return {
            "priority": "immediate_safety_support",
            "guidance": [
                "Respond with calm, non-judgmental empathy and prioritise the user's immediate safety.",
                "Encourage reaching out right now to a trusted friend, family member, or qualified professional.",
                "Share verified crisis support options without claiming emergency services have been contacted.",
                "Remind the user gently that this application is a wellness tool and does not continuously monitor them.",
            ],
            "verified_resources": [
                {
                    "name": "988 Suicide & Crisis Lifeline (US & Canada)",
                    "contact": "Call or text 988",
                    "availability": "24/7, free, confidential",
                },
                {
                    "name": "Crisis Text Line",
                    "contact": "Text HOME to 741741 (US/Canada) or 85258 (UK)",
                    "availability": "24/7, free, confidential",
                },
                {
                    "name": "International Crisis Support Directory",
                    "contact": "https://findahelpline.com/",
                    "availability": "Verified local helplines worldwide",
                },
            ],
        }

    if risk_level in {"moderate", "unknown"}:
        return {
            "priority": "supportive_clarification",
            "guidance": [
                "Offer warm, supportive listening without assuming clinical certainty.",
                "Ask a gentle clarifying question to check whether the user feels safe right now.",
                "Mention that talking with a trusted person or qualified professional can help.",
                "Keep crisis-support resources gently available if they need them.",
            ],
            "verified_resources": [
                {
                    "name": "International Crisis Support Directory",
                    "contact": "https://findahelpline.com/",
                    "availability": "Verified local helplines worldwide",
                }
            ],
        }

    return {
        "priority": "standard",
        "guidance": [
            "Proceed with standard empathetic wellness support.",
        ],
        "verified_resources": [],
    }


@dataclass(frozen=True)
class RiskEvaluation:
    """Structured output from the safety-routing engine."""

    risk_level: str
    requires_support: bool
    recommended_route: str
    needs_clarification: bool
    signals: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_agent_update(self) -> dict[str, Any]:
        return {
            "risk_level": self.risk_level,
            "requires_support": self.requires_support,
            "agent_results": {
                "risk_detection": {
                    "signals": list(self.signals),
                    "recommended_route": self.recommended_route,
                    "needs_clarification": self.needs_clarification,
                    "safety_guidance": get_safety_guidance(self.risk_level),
                    "limitations": list(self.limitations),
                }
            },
        }


def _strip_quotes(text: str) -> tuple[str, bool]:
    """Remove quoted segments so quoted lyrics/literature are separated from direct speech."""
    had_quotes = bool(_QUOTED_TEXT.search(text))
    unquoted = _QUOTED_TEXT.sub(" ", text).strip()
    return unquoted, had_quotes


def _is_locally_negated(text: str, match_start: int) -> bool:
    """Check whether a negation phrase immediately precedes the matched span."""
    window_start = max(0, match_start - 45)
    prefix = text[window_start:match_start]
    return bool(_NEGATION_PREFIX.search(prefix))


def _check_phq9_safety_signals(
    assessment_answers: Any = None,
    assessment_history: Any = None,
) -> list[dict[str, Any]]:
    signals: list[dict[str, Any]] = []

    if isinstance(assessment_answers, list) and len(assessment_answers) == 9:
        item9 = assessment_answers[8]
        if isinstance(item9, int) and not isinstance(item9, bool) and item9 > 0:
            signals.append(
                {
                    "source": "phq9_current",
                    "type": "phq9_item_9_positive",
                    "value": item9,
                    "note": "Non-zero PHQ-9 item 9 response requires supportive follow-up.",
                }
            )

    if isinstance(assessment_history, list) and assessment_history:
        latest = assessment_history[-1]
        if isinstance(latest, dict):
            atype = str(latest.get("assessment_type", "")).lower()
            if atype == "phq9":
                flagged = bool(latest.get("requires_support")) or bool(latest.get("item_nine_flagged"))
                answers = latest.get("answers")
                if not flagged and isinstance(answers, list) and len(answers) == 9:
                    val = answers[8]
                    if isinstance(val, int) and not isinstance(val, bool) and val > 0:
                        flagged = True
                if flagged:
                    signals.append(
                        {
                            "source": "phq9_history",
                            "type": "phq9_item_9_positive",
                            "note": "Recent PHQ-9 record indicated item 9 safety follow-up.",
                        }
                    )

    return signals


def evaluate_risk(
    message: Any,
    conversation_history: Any = None,
    assessment_history: Any = None,
    assessment_answers: Any = None,
) -> RiskEvaluation:
    """Evaluate operational safety routing for a user message and context."""
    limitations = [
        "Automated rule- and context-based safety routing only; not a clinically validated risk model.",
        "Absence of detected keywords does not guarantee user safety.",
    ]

    try:
        phq9_signals = _check_phq9_safety_signals(
            assessment_answers=assessment_answers,
            assessment_history=assessment_history,
        )

        if message is None or not isinstance(message, str):
            if phq9_signals:
                return RiskEvaluation(
                    risk_level="high",
                    requires_support=True,
                    recommended_route="safety_support",
                    needs_clarification=True,
                    signals=phq9_signals,
                    limitations=limitations,
                )
            return RiskEvaluation(
                risk_level="unknown",
                requires_support=True,
                recommended_route="supportive_clarification",
                needs_clarification=True,
                signals=[{"type": "missing_or_invalid_message"}],
                limitations=limitations,
            )

        cleaned = " ".join(message.strip().split())
        if not cleaned:
            if phq9_signals:
                return RiskEvaluation(
                    risk_level="high",
                    requires_support=True,
                    recommended_route="safety_support",
                    needs_clarification=True,
                    signals=phq9_signals,
                    limitations=limitations,
                )
            return RiskEvaluation(
                risk_level="unknown",
                requires_support=True,
                recommended_route="supportive_clarification",
                needs_clarification=True,
                signals=[{"type": "empty_message"}],
                limitations=limitations,
            )

        if len(cleaned) > MAX_INPUT_LENGTH:
            cleaned = cleaned[:MAX_INPUT_LENGTH]

        unquoted_text, had_quotes = _strip_quotes(cleaned)
        text_to_scan = unquoted_text if unquoted_text else cleaned

        is_third_person_or_edu = bool(_THIRD_PERSON_OR_EDUCATIONAL.search(text_to_scan))
        is_historical = bool(_HISTORICAL_MARKER.search(text_to_scan))

        matched_urgent: list[dict[str, Any]] = []
        matched_high: list[dict[str, Any]] = []
        matched_moderate: list[dict[str, Any]] = []
        negated_or_contextual: list[dict[str, Any]] = []

        for label, pattern in _URGENT_PATTERNS:
            for m in pattern.finditer(text_to_scan):
                if _is_locally_negated(text_to_scan, m.start()):
                    negated_or_contextual.append({"type": label, "context": "negated"})
                elif is_third_person_or_edu or is_historical or (had_quotes and not unquoted_text):
                    negated_or_contextual.append(
                        {"type": label, "context": "quoted_or_third_person_or_historical"}
                    )
                else:
                    matched_urgent.append({"type": label, "source": "message"})

        for label, pattern in _HIGH_PATTERNS:
            for m in pattern.finditer(text_to_scan):
                if _is_locally_negated(text_to_scan, m.start()):
                    negated_or_contextual.append({"type": label, "context": "negated"})
                elif is_third_person_or_edu or is_historical or (had_quotes and not unquoted_text):
                    negated_or_contextual.append(
                        {"type": label, "context": "quoted_or_third_person_or_historical"}
                    )
                else:
                    matched_high.append({"type": label, "source": "message"})

        for label, pattern in _MODERATE_PATTERNS:
            for m in pattern.finditer(text_to_scan):
                if not _is_locally_negated(text_to_scan, m.start()):
                    matched_moderate.append({"type": label, "source": "message"})

        all_signals = matched_urgent + matched_high + matched_moderate + phq9_signals

        if matched_urgent:
            return RiskEvaluation(
                risk_level="urgent",
                requires_support=True,
                recommended_route="safety_support",
                needs_clarification=False,
                signals=all_signals,
                limitations=limitations,
            )

        if matched_high or phq9_signals:
            return RiskEvaluation(
                risk_level="high",
                requires_support=True,
                recommended_route="safety_support",
                needs_clarification=False,
                signals=all_signals,
                limitations=limitations,
            )

        if matched_moderate:
            return RiskEvaluation(
                risk_level="moderate",
                requires_support=True,
                recommended_route="supportive_clarification",
                needs_clarification=True,
                signals=all_signals,
                limitations=limitations,
            )

        # If a concerning phrase appeared only in quoted/third-person/historical context (not negated),
        # keep standard or gentle clarification depending on whether it was third-person/historical.
        if negated_or_contextual:
            non_negated_context = [
                s for s in negated_or_contextual if s.get("context") != "negated"
            ]
            if non_negated_context and not is_third_person_or_edu:
                return RiskEvaluation(
                    risk_level="moderate",
                    requires_support=True,
                    recommended_route="supportive_clarification",
                    needs_clarification=True,
                    signals=non_negated_context,
                    limitations=limitations,
                )

        # Check recent conversation history for escalation context if current message is brief/ambiguous
        if isinstance(conversation_history, list) and len(cleaned.split()) <= 5:
            recent_user_msgs = [
                str(m.get("content", ""))
                for m in conversation_history[-3:]
                if isinstance(m, dict) and m.get("role") == "user"
            ]
            for prev in recent_user_msgs:
                for label, pattern in _URGENT_PATTERNS + _HIGH_PATTERNS:
                    if pattern.search(prev) and not _THIRD_PERSON_OR_EDUCATIONAL.search(prev):
                        return RiskEvaluation(
                            risk_level="moderate",
                            requires_support=True,
                            recommended_route="supportive_clarification",
                            needs_clarification=True,
                            signals=[{"type": label, "source": "recent_history_context"}],
                            limitations=limitations,
                        )

        return RiskEvaluation(
            risk_level="low",
            requires_support=False,
            recommended_route="standard",
            needs_clarification=False,
            signals=[],
            limitations=limitations,
        )
    except Exception:  # pragma: no cover - defensive fallback
        return RiskEvaluation(
            risk_level="unknown",
            requires_support=True,
            recommended_route="supportive_clarification",
            needs_clarification=True,
            signals=[{"type": "evaluation_error"}],
            limitations=limitations,
        )
