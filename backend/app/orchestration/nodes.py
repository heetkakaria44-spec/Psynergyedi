"""LangGraph node implementations and partial-state merging helpers."""

from __future__ import annotations

from typing import Any

from app.contracts.agent import AgentState
from app.orchestration.registry import AgentRegistry
from app.orchestration.routing import classify_intent, select_specialised_agents
from app.orchestration.safety import (
    build_clarification_response,
    build_safety_support_response,
    validate_final_response,
)


def _dedupe_str_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _dedupe_dict_list(items: list[dict[str, Any]], key_fields: tuple[str, ...]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, ...]] = set()
    result: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        key = tuple(item.get(field) for field in key_fields)
        if not any(key):
            key = (repr(sorted(item.items())),)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def merge_agent_update(
    state: AgentState,
    agent_id: str,
    update: dict[str, Any] | None,
    *,
    succeeded: bool,
    error_message: str | None = None,
) -> dict[str, Any]:
    """Merge an individual agent's partial update into shared state without overwriting siblings."""
    merged_results: dict[str, Any] = dict(state.get("agent_results") or {})
    merged_agents_used: list[str] = list(state.get("agents_used") or [])
    merged_errors: list[str] = list(state.get("errors") or [])
    merged_docs: list[dict[str, Any]] = list(state.get("retrieved_documents") or [])
    merged_recs: list[dict[str, Any]] = list(state.get("recommendations") or [])
    merged_sources: list[dict[str, Any]] = list(state.get("response_sources") or [])

    if succeeded:
        merged_agents_used = _dedupe_str_list([*merged_agents_used, agent_id])
    if error_message:
        merged_errors = _dedupe_str_list([*merged_errors, error_message])

    patch: dict[str, Any] = {
        "agent_results": merged_results,
        "agents_used": merged_agents_used,
        "errors": merged_errors,
        "retrieved_documents": merged_docs,
        "recommendations": merged_recs,
        "response_sources": merged_sources,
    }

    if not update:
        if error_message:
            merged_results[agent_id] = {"error": error_message}
        return patch

    # Namespace agent-specific outputs cleanly
    incoming_agent_results = update.get("agent_results")
    if isinstance(incoming_agent_results, dict):
        for ns_key, ns_val in incoming_agent_results.items():
            if isinstance(ns_val, dict) and isinstance(merged_results.get(ns_key), dict):
                merged_results[ns_key] = {**merged_results[ns_key], **ns_val}
            else:
                merged_results[ns_key] = ns_val
    elif agent_id not in merged_results:
        merged_results[agent_id] = {}

    if isinstance(update.get("agents_used"), list):
        patch["agents_used"] = _dedupe_str_list(
            [*merged_agents_used, *[str(a) for a in update["agents_used"]]]
        )

    if isinstance(update.get("errors"), list):
        patch["errors"] = _dedupe_str_list(
            [*merged_errors, *[str(e) for e in update["errors"]]]
        )

    if isinstance(update.get("retrieved_documents"), list):
        patch["retrieved_documents"] = _dedupe_dict_list(
            [*merged_docs, *update["retrieved_documents"]],
            ("document_id", "title", "excerpt"),
        )

    if isinstance(update.get("recommendations"), list):
        patch["recommendations"] = _dedupe_dict_list(
            [*merged_recs, *update["recommendations"]],
            ("id", "title"),
        )

    if isinstance(update.get("response_sources"), list):
        patch["response_sources"] = _dedupe_dict_list(
            [*merged_sources, *update["response_sources"]],
            ("document_id", "title", "source"),
        )

    for scalar_key in ("emotion", "intent", "risk_level", "requires_support", "final_response", "transcription"):
        if scalar_key in update and update[scalar_key] is not None:
            patch[scalar_key] = update[scalar_key]

    return patch


def build_graph_nodes(registry: AgentRegistry) -> dict[str, Any]:
    """Create LangGraph node callables bound to the given AgentRegistry."""

    async def validate_request_node(state: AgentState) -> dict[str, Any]:
        message = (state.get("message") or "").strip()
        req_ctx = dict(state.get("request_context") or {})
        req_ctx.setdefault("fallback_used", False)
        return {
            "message": message,
            "request_context": req_ctx,
            "agents_used": list(state.get("agents_used") or []),
            "agent_results": dict(state.get("agent_results") or {}),
            "errors": list(state.get("errors") or []),
            "retrieved_documents": list(state.get("retrieved_documents") or []),
            "recommendations": list(state.get("recommendations") or []),
            "response_sources": list(state.get("response_sources") or []),
        }

    async def load_context_node(state: AgentState) -> dict[str, Any]:
        # Context may already be pre-populated by OrchestrationService from DB
        return {
            "user_context": dict(state.get("user_context") or {}),
            "conversation_history": list(state.get("conversation_history") or []),
            "mood_history": list(state.get("mood_history") or []),
            "assessment_history": list(state.get("assessment_history") or []),
            "journal_history": list(state.get("journal_history") or []),
            "intervention_history": list(state.get("intervention_history") or []),
            "current_preferences": dict(state.get("current_preferences") or {}),
        }

    async def risk_detection_node(state: AgentState) -> dict[str, Any]:
        exec_res, update = await registry.invoke("risk_detection", state)
        if not exec_res.success or update is None:
            # Conservative fallback: never silently assume low risk
            req_ctx = dict(state.get("request_context") or {})
            req_ctx["fallback_used"] = True
            merged = merge_agent_update(
                state,
                "risk_detection",
                {
                    "risk_level": "unknown",
                    "requires_support": True,
                    "agent_results": {
                        "risk_detection": {
                            "signals": ["safety_agent_unavailable"],
                            "recommended_route": "safety_support",
                            "error": exec_res.error,
                        }
                    },
                },
                succeeded=False,
                error_message=exec_res.error,
            )
            merged["request_context"] = req_ctx
            return merged

        return merge_agent_update(state, "risk_detection", update, succeeded=True)

    async def safety_support_node(state: AgentState) -> dict[str, Any]:
        req_ctx = dict(state.get("request_context") or {})
        if "risk_detection" not in (state.get("agents_used") or []):
            req_ctx["fallback_used"] = True
        response_text = build_safety_support_response(state)
        return {
            "intent": "safety_support",
            "requires_support": True,
            "recommendations": [],  # Safety overrides routine recommendations
            "final_response": response_text,
            "request_context": req_ctx,
        }

    async def clarification_node(state: AgentState) -> dict[str, Any]:
        response_text = build_clarification_response(state)
        return {
            "intent": "safety_support",
            "requires_support": True,
            "final_response": response_text,
        }

    async def intent_classification_node(state: AgentState) -> dict[str, Any]:
        intent = classify_intent(state)
        return {"intent": intent}

    async def specialised_agents_node(state: AgentState) -> dict[str, Any]:
        selected = select_specialised_agents(state)
        working_state: AgentState = dict(state)
        req_ctx = dict(working_state.get("request_context") or {})

        for agent_id in selected:
            exec_res, update = await registry.invoke(agent_id, working_state)
            if exec_res.success and update is not None:
                patch = merge_agent_update(working_state, agent_id, update, succeeded=True)
            else:
                req_ctx["fallback_used"] = True
                patch = merge_agent_update(
                    working_state,
                    agent_id,
                    None,
                    succeeded=False,
                    error_message=exec_res.error,
                )
            working_state.update(patch)  # type: ignore[arg-type]

        working_state["request_context"] = req_ctx
        return {
            "agent_results": working_state.get("agent_results", {}),
            "agents_used": working_state.get("agents_used", []),
            "errors": working_state.get("errors", []),
            "retrieved_documents": working_state.get("retrieved_documents", []),
            "recommendations": working_state.get("recommendations", []),
            "response_sources": working_state.get("response_sources", []),
            "emotion": working_state.get("emotion"),
            "final_response": working_state.get("final_response"),
            "transcription": working_state.get("transcription"),
            "request_context": req_ctx,
        }

    async def personalisation_node(state: AgentState) -> dict[str, Any]:
        exec_res, update = await registry.invoke("personalisation", state)
        if exec_res.success and update is not None:
            return merge_agent_update(state, "personalisation", update, succeeded=True)

        # Personalisation is optional enhancement; do not break main flow if not yet merged
        return merge_agent_update(
            state,
            "personalisation",
            None,
            succeeded=False,
            error_message=exec_res.error,
        )

    async def response_assembly_node(state: AgentState) -> dict[str, Any]:
        req_ctx = dict(state.get("request_context") or {})
        agent_results = state.get("agent_results") or {}
        recommendations = list(state.get("recommendations") or [])
        existing_final = (state.get("final_response") or "").strip()

        for model_agent in ("emotional_support", "intervention"):
            agent_meta = agent_results.get(model_agent)
            if isinstance(agent_meta, dict) and agent_meta.get("fallback_used"):
                req_ctx["fallback_used"] = True

        parts: list[str] = []
        if existing_final:
            parts.append(existing_final)

        intervention_res = agent_results.get("intervention")
        if isinstance(intervention_res, dict):
            adapted_intro = intervention_res.get("adapted_intro")
            selected_items = intervention_res.get("selected_interventions") or []
            if isinstance(adapted_intro, str) and adapted_intro.strip() and adapted_intro.strip() not in parts:
                parts.append(adapted_intro.strip())
            elif not existing_final and isinstance(selected_items, list) and selected_items:
                top_item = selected_items[0]
                if isinstance(top_item, dict):
                    title = str(top_item.get("title") or "Guided Wellness Activity")
                    desc = str(top_item.get("description") or "").strip()
                    steps = [str(s).strip() for s in (top_item.get("steps") or []) if str(s).strip()]
                    lines = [f"Here is a self-guided exercise you can try: **{title}**."]
                    if desc:
                        lines.append(desc)
                    if steps:
                        lines.append("Steps:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps[:5], start=1)))
                    parts.append("\n\n".join(lines))

            if isinstance(selected_items, list) and not recommendations:
                for item in selected_items:
                    if not isinstance(item, dict) or not item.get("title"):
                        continue
                    recommendations.append(
                        {
                            "id": str(item.get("id") or ""),
                            "intervention_id": str(item.get("id") or ""),
                            "title": str(item.get("title")),
                            "description": str(item.get("description") or ""),
                            "category": str(item.get("category") or "wellness"),
                            "duration_minutes": item.get("duration_minutes"),
                            "reason": str(
                                intervention_res.get("reason")
                                or "Selected from the PSYNERGY wellness library."
                            ),
                        }
                    )

        if not existing_final:
            for agent_key in ("emotional_support", "behavioural_analysis", "assessment"):
                res = agent_results.get(agent_key)
                if isinstance(res, dict):
                    candidate = (
                        res.get("response")
                        or res.get("summary")
                        or res.get("interpretation")
                        or res.get("message")
                    )
                    if isinstance(candidate, str) and candidate.strip() and candidate.strip() not in parts:
                        parts.append(candidate.strip())
                    elif agent_key == "assessment" and isinstance(res.get("questionnaire"), dict):
                        q = res["questionnaire"]
                        parts.append(
                            f"You can complete the **{q.get('title', 'screening questionnaire')}** "
                            f"({q.get('question_count', '')} items) on the Assessments page to receive a "
                            "non-diagnostic wellness overview."
                        )

        if parts:
            assembled = "\n\n".join(parts)
            return {
                "final_response": assembled,
                "recommendations": recommendations,
                "request_context": req_ctx,
            }

        # Honest deterministic limited-support fallback when no generative/domain agent produced text
        req_ctx["fallback_used"] = True
        intent = state.get("intent") or "general_wellness"
        fallback_message = (
            "Thank you for reaching out. PSYNERGY AI's generative support agents are currently in limited-support "
            "mode because the AI/intelligence modules are unavailable right now. "
            f"(Detected intent: {intent}).\n\n"
            "While full AI responses are unavailable, you can still log a mood check-in, write in your journal, "
            "or take a PHQ-9 / GAD-7 wellness check-in. If you need immediate human support, please reach out to "
            "a trusted person or qualified professional."
        )
        return {
            "final_response": fallback_message,
            "recommendations": recommendations,
            "request_context": req_ctx,
        }

    async def final_safety_validation_node(state: AgentState) -> dict[str, Any]:
        raw_response = state.get("final_response") or ""
        validated_text, violations = validate_final_response(raw_response, state)
        errors = list(state.get("errors") or [])
        req_ctx = dict(state.get("request_context") or {})
        if violations:
            errors = _dedupe_str_list([*errors, *violations])
            req_ctx["safety_validation_triggered"] = True
        return {
            "final_response": validated_text,
            "errors": errors,
            "request_context": req_ctx,
        }

    return {
        "validate_request": validate_request_node,
        "load_context": load_context_node,
        "risk_detection": risk_detection_node,
        "safety_support_response": safety_support_node,
        "clarification_response": clarification_node,
        "intent_classification": intent_classification_node,
        "specialised_agents": specialised_agents_node,
        "personalisation": personalisation_node,
        "response_assembly": response_assembly_node,
        "final_safety_validation": final_safety_validation_node,
    }
