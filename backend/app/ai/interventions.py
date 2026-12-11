"""Shared wellness intervention catalogue and context-aware selection."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

CATALOGUE_PATH = Path(__file__).resolve().parents[2] / "resources" / "interventions" / "catalogue.json"
REQUIRED_INTERVENTION_FIELDS = (
    "id",
    "title",
    "description",
    "category",
    "duration_minutes",
    "steps",
    "suitable_contexts",
    "optional_cautions",
    "source",
)

_CACHED_CATALOGUE: list[dict[str, Any]] | None = None

_KEYWORD_CATEGORY_HINTS: dict[str, tuple[str, ...]] = {
    "breathing": ("breath", "breathing", "hyperventilat", "panic", "calm down", "heart racing"),
    "grounding": ("grounding", "spiral", "dizzy", "overwhelmed", "dissociat", "panicking", "54321"),
    "relaxation": ("tense", "tension", "muscle", "tight", "shoulders", "relax"),
    "journaling": ("journal", "write", "writing", "express", "reflect"),
    "cbt": ("reframe", "negative thought", "overthinking", "self-criticism", "catastroph"),
    "mindfulness": ("mindful", "present", "meditat", "focus"),
    "academic_stress": ("exam", "study", "assignment", "deadline", "college", "homework", "class"),
    "sleep": ("sleep", "insomnia", "bedtime", "night", "tired", "awake"),
    "routine": ("routine", "schedule", "habit", "structure", "morning"),
    "behavioural_activation": ("lonely", "alone", "unmotivated", "low energy", "isolated", "stuck"),
}


def _validate_item(item: dict[str, Any]) -> dict[str, Any]:
    for field in REQUIRED_INTERVENTION_FIELDS:
        if field not in item:
            raise ValueError(f"Intervention entry missing required field '{field}'.")
    if not isinstance(item["id"], str) or not item["id"].strip():
        raise ValueError("Intervention 'id' must be a non-empty string.")
    if not isinstance(item["steps"], list) or len(item["steps"]) < 2:
        raise ValueError(f"Intervention '{item['id']}' must include actionable steps.")
    if not isinstance(item["duration_minutes"], (int, float)) or item["duration_minutes"] <= 0:
        raise ValueError(f"Intervention '{item['id']}' duration_minutes must be positive.")
    return item


def get_intervention_catalogue() -> list[dict[str, Any]]:
    """Return a deep-copied list of all reviewed wellness interventions."""
    global _CACHED_CATALOGUE
    if _CACHED_CATALOGUE is None:
        raw = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or not raw:
            raise ValueError("Intervention catalogue must be a non-empty JSON list.")
        seen_ids: set[str] = set()
        validated: list[dict[str, Any]] = []
        for entry in raw:
            item = _validate_item(entry)
            if item["id"] in seen_ids:
                raise ValueError(f"Duplicate intervention id '{item['id']}'.")
            seen_ids.add(item["id"])
            validated.append(item)
        _CACHED_CATALOGUE = validated
    return copy.deepcopy(_CACHED_CATALOGUE)


def get_intervention_by_id(intervention_id: str) -> dict[str, Any] | None:
    """Look up a single intervention by its stable identifier."""
    if not isinstance(intervention_id, str) or not intervention_id.strip():
        return None
    target = intervention_id.strip()
    for item in get_intervention_catalogue():
        if item["id"] == target:
            return item
    return None


def select_interventions(
    *,
    emotion: str = "unknown",
    message: str = "",
    intent: str = "",
    requested_category: str | None = None,
    preferences: dict[str, Any] | None = None,
    feedback_history: list[dict[str, Any]] | None = None,
    risk_level: str = "low",
    requires_support: bool = False,
    limit: int = 2,
) -> dict[str, Any]:
    """Select contextually relevant, non-clinical wellness intervention candidates."""
    if risk_level in {"high", "urgent"} or requires_support:
        return {
            "selected": [],
            "reason": "Safety support takes priority over routine wellness exercises.",
            "context_used": ["safety_routing"],
            "safety_override": True,
        }

    if limit <= 0:
        return {
            "selected": [],
            "reason": "No candidates requested.",
            "context_used": [],
            "safety_override": False,
        }

    catalogue = get_intervention_catalogue()
    prefs = preferences if isinstance(preferences, dict) else {}
    msg_lower = str(message or "").lower()
    emotion_clean = str(emotion or "unknown").strip().lower()
    intent_clean = str(intent or "").strip().lower()

    max_duration = prefs.get("max_intervention_minutes")
    raw_pref_cats = (
        prefs.get("preferred_interventions")
        or prefs.get("preferred_intervention_categories")
        or []
    )
    preferred_categories = {
        str(c).strip().lower()
        for c in raw_pref_cats
        if str(c).strip()
    }
    excluded_ids = {
        str(i).strip()
        for i in (prefs.get("excluded_interventions") or [])
        if str(i).strip()
    }

    # Incorporate explicit unhelpful feedback if consent/history supplied
    unhelpful_ids: set[str] = set()
    helpful_ids: set[str] = set()
    if isinstance(feedback_history, list):
        for rec in feedback_history:
            if not isinstance(rec, dict):
                continue
            iid = str(rec.get("intervention_id", "")).strip()
            if not iid:
                continue
            if rec.get("helpful") is False:
                unhelpful_ids.add(iid)
            elif rec.get("helpful") is True:
                helpful_ids.add(iid)

    req_cat = requested_category.strip().lower() if isinstance(requested_category, str) and requested_category.strip() else None
    if req_cat:
        filtered = [item for item in catalogue if item["category"].lower() == req_cat and item["id"] not in excluded_ids]
        if not filtered:
            return {
                "selected": [],
                "reason": f"No reviewed interventions found for category '{req_cat}'.",
                "context_used": ["requested_category"],
                "safety_override": False,
            }
        pool = filtered
    else:
        pool = [item for item in catalogue if item["id"] not in excluded_ids]

    if isinstance(max_duration, (int, float)) and max_duration > 0:
        duration_pool = [item for item in pool if item["duration_minutes"] <= max_duration]
        if duration_pool:
            pool = duration_pool

    if not pool:
        return {
            "selected": [],
            "reason": "No eligible interventions matched current filters.",
            "context_used": ["preferences"],
            "safety_override": False,
        }

    inferred_categories: set[str] = set()
    for cat, hints in _KEYWORD_CATEGORY_HINTS.items():
        if any(hint in msg_lower for hint in hints):
            inferred_categories.add(cat)

    context_used: list[str] = []
    if emotion_clean not in {"", "unknown"}:
        context_used.append(f"emotion:{emotion_clean}")
    if inferred_categories:
        context_used.append("message_keywords")
    if req_cat:
        context_used.append(f"category:{req_cat}")
    if preferred_categories:
        context_used.append("user_preferences")
    if helpful_ids or unhelpful_ids:
        context_used.append("feedback_history")

    scored: list[tuple[float, dict[str, Any]]] = []
    for item in pool:
        score = 0.0
        cat = item["category"].lower()
        contexts = {c.lower() for c in item.get("suitable_contexts", [])}

        if emotion_clean in contexts:
            score += 3.0
        if cat in inferred_categories:
            score += 4.0
        if req_cat and cat == req_cat:
            score += 5.0
        if cat in preferred_categories:
            score += 2.0
        if intent_clean and intent_clean in cat:
            score += 1.5
        if item["id"] in helpful_ids:
            score += 1.5
        if item["id"] in unhelpful_ids:
            score -= 2.5
        # Prefer brief accessible exercises slightly when scores tie
        score += max(0.0, (20 - float(item["duration_minutes"])) * 0.02)
        scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    selected = [pair[1] for pair in scored[:limit]]

    reasons: list[str] = []
    if req_cat:
        reasons.append(f"requested category '{req_cat}'")
    if inferred_categories:
        reasons.append("topics mentioned in your message")
    if emotion_clean not in {"", "unknown"}:
        reasons.append(f"current '{emotion_clean}' emotional context")
    reason_text = (
        "Selected based on " + ", ".join(reasons) + "."
        if reasons
        else "Selected general low-intensity wellness exercises from the reviewed catalogue."
    )

    return {
        "selected": selected,
        "reason": reason_text,
        "context_used": context_used,
        "safety_override": False,
    }

