"""Explainable weighted recommendation-ranking engine.

Consumes intervention candidates from Atharva's catalogue (or a provided
candidate list) and ranks them using configurable engineering weights.
"""

from __future__ import annotations

from typing import Any

DEFAULT_WEIGHTS: dict[str, float] = {
    "context_relevance": 0.35,
    "explicit_preference": 0.25,
    "previous_helpfulness": 0.20,
    "diversity": 0.10,
    "recency": 0.10,
}

# Fallback catalogue shape used only when Atharva's app.ai.interventions is unavailable
DEFAULT_INTERVENTION_CANDIDATES: list[dict[str, Any]] = [
    {
        "id": "breathing-paced",
        "title": "Box breathing exercise",
        "description": "A 4-4-4-4 paced breathing routine to help settle acute tension.",
        "category": "breathing",
        "duration_minutes": 5,
        "tags": ["stress", "anxiety", "overwhelmed", "panic"],
    },
    {
        "id": "grounding-54321",
        "title": "5-4-3-2-1 sensory grounding",
        "description": "Notice five things you see, four you feel, three you hear, two you smell, and one you taste.",
        "category": "grounding",
        "duration_minutes": 5,
        "tags": ["anxiety", "overwhelmed", "restless", "stressed"],
    },
    {
        "id": "relaxation-body-scan",
        "title": "Brief mindful body scan",
        "description": "Gently check in with physical tension from head to toe without judgment.",
        "category": "mindfulness",
        "duration_minutes": 8,
        "tags": ["tired", "stressed", "neutral", "calm"],
    },
    {
        "id": "cbt-thought-reframing",
        "title": "CBT-inspired thought reflection",
        "description": "Write down a stressful thought, the evidence for and against it, and a balanced alternative.",
        "category": "cbt_reflection",
        "duration_minutes": 10,
        "tags": ["sad", "low", "anxious", "academic", "stressed"],
    },
    {
        "id": "sleep-wind-down",
        "title": "Evening sleep wind-down routine",
        "description": "A short checklist to dim screens, jot down tomorrow's tasks, and prepare for rest.",
        "category": "sleep_routine",
        "duration_minutes": 10,
        "tags": ["tired", "sleep", "exhausted", "fatigued"],
    },
    {
        "id": "academic-study-reset",
        "title": "Study stress reset",
        "description": "Break an overwhelming academic task into one small 15-minute step.",
        "category": "study_stress",
        "duration_minutes": 5,
        "tags": ["academic", "workload", "stressed", "overwhelmed"],
    },
]


def load_intervention_candidates() -> tuple[list[dict[str, Any]], bool]:
    """Load Atharva's canonical intervention catalogue when integrated, else fallback."""
    try:
        from app.ai.interventions import get_intervention_catalogue  # type: ignore[import-not-found]

        catalogue = get_intervention_catalogue()
        if isinstance(catalogue, list):
            return catalogue, True
    except (ModuleNotFoundError, ImportError):
        pass
    return DEFAULT_INTERVENTION_CANDIDATES, False


def _compute_context_relevance(
    candidate: dict[str, Any],
    emotion: str | None,
    intent: str | None,
    recent_mood: float | None,
    recent_stress: float | None,
) -> tuple[float, list[str]]:
    score = 0.25  # neutral baseline when context is sparse
    reasons: list[str] = []

    tags = {str(t).lower() for t in candidate.get("tags", [])}
    category = str(candidate.get("category", "")).lower()

    if emotion:
        emo = emotion.strip().lower()
        if emo in tags or emo in category:
            score += 0.45
            reasons.append(f"matches your current '{emo}' mood")

    if intent:
        intent_l = intent.strip().lower()
        if any(tok in tags or tok in category for tok in intent_l.replace("_", " ").split()):
            score += 0.25
            reasons.append("fits what you are asking about")

    if recent_stress is not None and recent_stress >= 4:
        if category in {"breathing", "grounding", "study_stress"}:
            score += 0.30
            reasons.append("selected for elevated recent stress")

    if recent_mood is not None and recent_mood <= 2:
        if category in {"cbt_reflection", "mindfulness", "grounding"}:
            score += 0.25
            reasons.append("tailored for recent low mood")

    return min(1.0, score), reasons


def _compute_preference_match(
    candidate: dict[str, Any],
    preferred_categories: list[str],
    wellness_goals: list[str],
) -> tuple[float, list[str]]:
    category = str(candidate.get("category", "")).lower()
    tags = {str(t).lower() for t in candidate.get("tags", [])}
    score = 0.0
    reasons: list[str] = []

    pref_set = {str(p).strip().lower() for p in preferred_categories if p}
    goal_tokens = {
        tok
        for g in wellness_goals
        if isinstance(g, str)
        for tok in g.lower().replace("_", " ").split()
    }

    if category in pref_set:
        score += 0.7
        reasons.append(f"matches your preferred '{category}' category")
    if tags & goal_tokens or any(tok in category for tok in goal_tokens):
        score += 0.3
        reasons.append("aligns with your wellness goals")

    return min(1.0, score), reasons


def _compute_helpfulness_score(
    candidate: dict[str, Any],
    feedback_history: list[dict[str, Any]],
) -> float:
    if not feedback_history:
        return 0.5  # neutral prior when no feedback exists

    cid = str(candidate.get("id", ""))
    cat = str(candidate.get("category", "")).lower()
    helpful_hits = 0
    unhelpful_hits = 0

    for fb in feedback_history:
        if not isinstance(fb, dict):
            continue
        fb_id = str(fb.get("id") or fb.get("recommendation_id") or "")
        fb_cat = str(fb.get("category", "")).lower()
        if fb_id == cid or (cat and fb_cat == cat):
            if fb.get("helpful") is True:
                helpful_hits += 1
            elif fb.get("helpful") is False:
                unhelpful_hits += 1

    total = helpful_hits + unhelpful_hits
    if total == 0:
        return 0.5
    return helpful_hits / total


def rank_recommendations(
    candidates: list[dict[str, Any]] | None = None,
    emotion: str | None = None,
    intent: str | None = None,
    preferred_categories: list[str] | None = None,
    wellness_goals: list[str] | None = None,
    recent_mood: float | None = None,
    recent_stress: float | None = None,
    feedback_history: list[dict[str, Any]] | None = None,
    recently_suggested_ids: list[str] | None = None,
    limit: int = 3,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Rank intervention candidates with diversity control and repetition reduction."""
    pool = candidates if candidates is not None else DEFAULT_INTERVENTION_CANDIDATES
    if not pool:
        return []

    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    pref_cats = preferred_categories or []
    goals = wellness_goals or []
    fb_hist = feedback_history or []
    recent_ids = {str(rid) for rid in (recently_suggested_ids or [])}

    # Deduplicate candidates by id/title
    seen_keys: set[str] = set()
    unique_pool: list[dict[str, Any]] = []
    for item in pool:
        if not isinstance(item, dict):
            continue
        key = str(item.get("id") or item.get("title") or "")
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        unique_pool.append(item)

    scored_items: list[tuple[float, dict[str, Any]]] = []
    for item in unique_pool:
        ctx_score, ctx_reasons = _compute_context_relevance(
            item, emotion, intent, recent_mood, recent_stress
        )
        pref_score, pref_reasons = _compute_preference_match(item, pref_cats, goals)
        help_score = _compute_helpfulness_score(item, fb_hist)
        recency_score = 0.1 if str(item.get("id", "")) in recent_ids else 1.0

        # Base score before greedy diversity adjustment
        base_score = (
            w["context_relevance"] * ctx_score
            + w["explicit_preference"] * pref_score
            + w["previous_helpfulness"] * help_score
            + w["recency"] * recency_score
        )

        reasons = pref_reasons + ctx_reasons
        reason_text = (
            "Suggested because it " + " and ".join(reasons) + "."
            if reasons
            else "Suggested as a general wellness activity."
        )

        enriched = {
            "id": str(item.get("id", "")),
            "intervention_id": str(item.get("id", "")),
            "title": str(item.get("title", "Wellness activity")),
            "description": str(item.get("description", "")),
            "category": str(item.get("category", "general")),
            "duration_minutes": int(item.get("duration_minutes", 5)),
            "reason": reason_text,
            "_base_score": base_score,
        }
        scored_items.append((base_score, enriched))

    # Greedy selection with category diversity bonus
    selected: list[dict[str, Any]] = []
    used_categories: set[str] = set()
    remaining = [entry for _, entry in scored_items]

    while remaining and len(selected) < max(1, limit):
        best_idx = 0
        best_total = -1.0
        for idx, cand in enumerate(remaining):
            div_bonus = 1.0 if cand["category"] not in used_categories else 0.0
            total = cand["_base_score"] + w["diversity"] * div_bonus
            if total > best_total:
                best_total = total
                best_idx = idx

        chosen = remaining.pop(best_idx)
        used_categories.add(chosen["category"])
        chosen.pop("_base_score", None)
        chosen["score"] = round(best_total, 4)
        selected.append(chosen)

    return selected
