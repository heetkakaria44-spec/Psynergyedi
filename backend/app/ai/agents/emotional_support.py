"""Emotional Support Agent for PSYNERGY AI."""

from __future__ import annotations

import asyncio
from typing import Any

from app.ai.prompts import (
    build_emotional_support_messages,
    build_limited_support_response,
    validate_wellness_response,
)
from app.ai.providers import LLMProvider, get_llm_provider
from app.ai.retrieval import retrieve_knowledge_with_status

EMOTION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "overwhelm": ("overwhelmed", "too much", "drowning", "burnout", "burned out", "cant cope", "can't cope"),
    "anxiety": ("anxious", "anxiety", "worried", "worry", "nervous", "panic", "panicking", "on edge", "uneasy"),
    "stress": ("stressed", "stress", "pressure", "deadline", "exam", "workload", "tense"),
    "sadness": ("sad", "down", "depressed", "hopeless", "empty", "crying", "heartbroken", "grief"),
    "loneliness": ("lonely", "alone", "isolated", "no one", "nobody understands", "disconnected"),
    "frustration": ("frustrated", "frustrating", "annoyed", "stuck", "irritated"),
    "anger": ("angry", "furious", "mad", "rage", "resentful"),
    "positive": ("grateful", "happy", "better", "calm", "relieved", "good day", "proud", "hopeful"),
}


def interpret_emotional_context(message: str) -> str:
    """Interpret general descriptive emotional tone without making clinical claims."""
    cleaned = str(message or "").strip().lower()
    if not cleaned:
        return "unknown"

    matched_emotions: list[str] = []
    for label, keywords in EMOTION_KEYWORDS.items():
        if any(kw in cleaned for kw in keywords):
            matched_emotions.append(label)

    if len(matched_emotions) == 1:
        return matched_emotions[0]
    if len(matched_emotions) > 1:
        for priority in ("overwhelm", "anxiety", "sadness", "stress", "loneliness", "frustration", "anger"):
            if priority in matched_emotions:
                return priority
        return matched_emotions[0]

    if len(cleaned.split()) <= 3 or "?" in cleaned:
        return "unknown"
    return "neutral"


def _extract_preferences(state: dict[str, Any]) -> dict[str, Any]:
    """Merge canonical consent and preferences from user_context['consent'] and current_preferences."""
    prefs: dict[str, Any] = {}
    user_ctx = state.get("user_context")
    if isinstance(user_ctx, dict):
        prefs.update(user_ctx)
        nested_prefs = user_ctx.get("preferences")
        if isinstance(nested_prefs, dict):
            prefs.update(nested_prefs)
        nested_consent = user_ctx.get("consent")
        if isinstance(nested_consent, dict):
            prefs.update(nested_consent)
    curr_prefs = state.get("current_preferences")
    if isinstance(curr_prefs, dict):
        prefs.update(curr_prefs)
    return prefs


def _extract_consent_flags(state: dict[str, Any]) -> dict[str, bool]:
    """Resolve canonical boolean consent flags defaulting optional permissions to False."""
    user_ctx = state.get("user_context")
    consent_block = (
        user_ctx.get("consent")
        if isinstance(user_ctx, dict) and isinstance(user_ctx.get("consent"), dict)
        else {}
    )
    curr_prefs = (
        state.get("current_preferences")
        if isinstance(state.get("current_preferences"), dict)
        else {}
    )

    def _flag(name: str) -> bool:
        if name in consent_block:
            return bool(consent_block[name])
        if name in curr_prefs:
            return bool(curr_prefs[name])
        if isinstance(user_ctx, dict) and name in user_ctx:
            return bool(user_ctx[name])
        return False

    return {
        "external_ai_consent": _flag("external_ai_consent"),
        "memory_enabled": _flag("memory_enabled"),
        "journal_analysis_enabled": _flag("journal_analysis_enabled"),
        "voice_processing_consent": _flag("voice_processing_consent"),
    }


def _build_response_sources(retrieved_docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for doc in retrieved_docs:
        title = str(doc.get("title", "")).strip()
        source = str(doc.get("source", "")).strip()
        url = str(doc.get("source_url", "")).strip()
        key = (title, url)
        if not title or key in seen:
            continue
        seen.add(key)
        excerpt = str(doc.get("excerpt") or doc.get("chunk_text") or "").strip()[:320] or None
        score = doc.get("score") if doc.get("score") is not None else doc.get("similarity")
        sources.append(
            {
                "document_id": doc.get("document_id"),
                "title": title,
                "source": source,
                "source_url": url or None,
                "category": doc.get("category"),
                "excerpt": excerpt,
                "score": score,
                "similarity": doc.get("similarity", score),
            }
        )
    return sources


async def emotional_support_agent(
    state: dict[str, Any],
    *,
    provider: LLMProvider | None = None,
    retrieval_fn: Any | None = None,
) -> dict[str, Any]:
    """LangGraph node implementing empathetic, RAG-grounded wellness support."""
    message = str(state.get("message") or "").strip()
    risk_level = str(state.get("risk_level") or "unknown").strip().lower()
    requires_support = bool(state.get("requires_support", False))
    existing_agents_results = dict(state.get("agent_results") or {})
    errors = list(state.get("errors") or [])

    emotion = interpret_emotional_context(message)

    # Never bypass central safety routing when elevated or urgent safety concern is flagged
    if risk_level in {"high", "urgent"} or requires_support:
        return {
            "emotion": emotion,
            "retrieved_documents": [],
            "response_sources": [],
            "agent_results": {
                **existing_agents_results,
                "emotional_support": {
                    "emotion": emotion,
                    "provider": None,
                    "model": None,
                    "fallback_used": False,
                    "retrieved_count": 0,
                    "deferred_to_safety": True,
                },
            },
        }

    if not message:
        fallback_text = (
            "I did not receive a message yet. Whenever you feel ready, you can share "
            "what has been on your mind or ask for a gentle wellness exercise."
        )
        return {
            "emotion": "unknown",
            "retrieved_documents": [],
            "response_sources": [],
            "final_response": fallback_text,
            "agent_results": {
                **existing_agents_results,
                "emotional_support": {
                    "emotion": "unknown",
                    "provider": None,
                    "model": None,
                    "fallback_used": True,
                    "retrieved_count": 0,
                },
            },
        }

    preferences = _extract_preferences(state)
    consent = _extract_consent_flags(state)
    external_ai_consent = consent["external_ai_consent"]
    memory_enabled = consent["memory_enabled"]
    history = state.get("conversation_history") if memory_enabled else []
    preferences_for_prompt = {**preferences, "memory_enabled": memory_enabled}

    # Execute synchronous DB + embedding retrieval in a worker thread with its own scoped Session
    retrieved_docs: list[dict[str, Any]] = []
    retrieval_available = True
    if retrieval_fn is not None:
        try:
            outcome = retrieval_fn(message)
            if isinstance(outcome, dict) and "results" in outcome:
                retrieved_docs = list(outcome.get("results") or [])
                retrieval_available = bool(outcome.get("available", True))
                if outcome.get("error"):
                    errors.append(str(outcome["error"]))
            elif isinstance(outcome, list):
                retrieved_docs = outcome
        except Exception as exc:  # noqa: BLE001
            retrieval_available = False
            errors.append(f"Retrieval error: {exc}")
    else:
        outcome = await asyncio.to_thread(retrieve_knowledge_with_status, message)
        retrieved_docs = list(outcome.get("results") or [])
        retrieval_available = bool(outcome.get("available", True))
        if outcome.get("error"):
            errors.append(str(outcome["error"]))

    intervention_info = (
        existing_agents_results.get("intervention", {}).get("selected_interventions")
        if isinstance(existing_agents_results.get("intervention"), dict)
        else None
    )

    llm = provider or get_llm_provider()
    prompt_messages = build_emotional_support_messages(
        message=message,
        emotion=emotion,
        conversation_history=history if isinstance(history, list) else [],
        retrieved_documents=retrieved_docs,
        user_preferences=preferences_for_prompt,
        selected_interventions=intervention_info,
    )

    gen_result = await llm.generate(
        prompt_messages,
        temperature=0.45,
        max_tokens=280,
        external_ai_consent=external_ai_consent,
    )

    fallback_used = False
    final_text = ""
    if gen_result.get("success") and gen_result.get("text"):
        is_safe, violation = validate_wellness_response(gen_result["text"])
        if is_safe:
            final_text = gen_result["text"]
        else:
            fallback_used = True
            errors.append(violation or "Generated response failed safety validation.")
            final_text = build_limited_support_response(
                emotion=emotion,
                retrieved_documents=retrieved_docs,
            )
    else:
        fallback_used = True
        if gen_result.get("error"):
            errors.append(str(gen_result["error"]))
        final_text = build_limited_support_response(
            emotion=emotion,
            retrieved_documents=retrieved_docs,
            reason=gen_result.get("error"),
        )

    response_sources = _build_response_sources(retrieved_docs)

    update: dict[str, Any] = {
        "emotion": emotion,
        "retrieved_documents": retrieved_docs,
        "response_sources": response_sources,
        "final_response": final_text,
        "agent_results": {
            **existing_agents_results,
            "emotional_support": {
                "emotion": emotion,
                "provider": gen_result.get("provider"),
                "model": gen_result.get("model"),
                "fallback_used": fallback_used,
                "retrieved_count": len(retrieved_docs),
                "retrieval_available": retrieval_available,
            },
        },
    }
    if errors:
        update["errors"] = errors
    return update
