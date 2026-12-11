"""Priority safety-support responses and final output safety validation."""

from __future__ import annotations

import re

from app.contracts.agent import AgentState

_PROHIBITED_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\b(i\s+diagnose\s+you|you\s+have\s+(major\s+depressive|bipolar|schizophrenia|ptsd|gad)\b)", re.IGNORECASE),
        "Unsupported diagnostic language detected",
    ),
    (
        re.compile(r"\b(i\s+prescribe|take\s+\d+\s*mg\s+of|start\s+taking\s+(ssri|antidepressant|xanax|prozac|zoloft))\b", re.IGNORECASE),
        "Unsupported medication directive detected",
    ),
    (
        re.compile(r"\b(i\s+(have\s+)?(called|contacted|alerted)\s+(911|emergency\s+services|the\s+police|your\s+family))\b", re.IGNORECASE),
        "Fabricated emergency-service action detected",
    ),
    (
        re.compile(r"\b(guaranteed\s+to\s+cure|100%\s+cure)\b", re.IGNORECASE),
        "Unsupported recovery guarantee detected",
    ),
)

_SAFETY_SUPPORT_TEXT = (
    "I hear how difficult things feel right now, and your safety matters. "
    "PSYNERGY AI is an automated wellness support prototype and cannot provide crisis intervention "
    "or contact emergency services on your behalf.\n\n"
    "Please consider reaching out right away to someone who can support you in person or by phone:\n"
    "- Contact a trusted friend, family member, or healthcare professional.\n"
    "- If you are in immediate danger, contact your local emergency services.\n"
    "- If you are in the US or Canada, you can call or text **988** to reach the Suicide & Crisis Lifeline. "
    "Outside North America, you can find free, confidential local crisis services at https://findahelpline.com/.\n\n"
    "If you'd like to share what feels most overwhelming right now, I am here to listen."
)

_CONSERVATIVE_UNAVAILABLE_SAFETY_TEXT = (
    "I want to support you safely, and my automated safety-check component is temporarily unavailable. "
    "Because I cannot verify risk routing right now, I am providing conservative support information.\n\n"
    "If you are feeling overwhelmed or unsafe, please reach out to a trusted person, a qualified mental "
    "health professional, or local emergency services. In the US or Canada you can call or text **988**, "
    "and international confidential support directories are available at https://findahelpline.com/.\n\n"
    "PSYNERGY AI is a wellness support prototype and not a substitute for professional care."
)

_CLARIFICATION_TEXT = (
    "Thank you for sharing that with me. It sounds like you may be carrying a heavy load right now, "
    "and I want to check in with you gently.\n\n"
    "Are you feeling safe right now, or are you experiencing thoughts of hurting yourself? "
    "If you are in distress or unsafe, please consider reaching out to a trusted person, a healthcare "
    "professional, or a crisis helpline (such as calling or texting **988** in the US/Canada, or finding "
    "local support at https://findahelpline.com/).\n\n"
    "If you feel safe and would like to continue, let me know what would feel most helpful—talking "
    "through what's on your mind or trying a brief grounding exercise."
)


def build_safety_support_response(state: AgentState) -> str:
    """Return a supportive safety-first response when high/urgent/unknown risk is detected."""
    agents_used = state.get("agents_used") or []
    if "risk_detection" not in agents_used:
        return _CONSERVATIVE_UNAVAILABLE_SAFETY_TEXT
    return _SAFETY_SUPPORT_TEXT


def build_clarification_response(_state: AgentState) -> str:
    """Return a gentle clarification check-in for moderate/ambiguous safety concerns."""
    return _CLARIFICATION_TEXT


def validate_final_response(response_text: str, state: AgentState) -> tuple[str, list[str]]:
    """Screen assembled responses against safety and non-clinical boundary rules."""
    violations: list[str] = []
    text = (response_text or "").strip()

    if not text:
        return (
            "I am here to support your wellness. Could you share a little more about what would be most helpful right now?",
            ["Empty response replaced with conservative fallback"],
        )

    for pattern, reason in _PROHIBITED_PATTERNS:
        if pattern.search(text):
            violations.append(reason)

    if violations:
        safe_replacement = (
            build_safety_support_response(state)
            if state.get("requires_support") or state.get("risk_level") in {"high", "urgent", "unknown"}
            else (
                "I want to be thoughtful and clear about my boundaries: PSYNERGY AI is a general wellness "
                "support prototype and cannot diagnose conditions, prescribe medication, or replace professional "
                "care. If you'd like, we can talk through how you're feeling or explore a general relaxation or "
                "reflection exercise."
            )
        )
        return safe_replacement, violations

    return text, []
