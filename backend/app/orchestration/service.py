"""Service layer coordinating context loading, LangGraph execution, and consent-aware persistence."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contracts.agent import AgentState
from app.contracts.schemas import (
    ChatRequest,
    ChatResponse,
    RecommendationResult,
    RetrievedDocument,
    SafetyResult,
)
from app.core.config import get_settings
from app.core.consent import can_persist_conversation
from app.core.exceptions import NotFoundError, ValidationAppError
from app.database.models import ConversationMessage, ConversationSession, User
from app.orchestration.context import load_authorised_user_context
from app.orchestration.graph import build_orchestration_graph
from app.orchestration.registry import AgentRegistry


def _normalise_recommendations(raw_items: list[dict[str, Any]]) -> list[RecommendationResult]:
    results: list[RecommendationResult] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        description = str(item.get("description") or "").strip()
        if not title or not description:
            continue
        results.append(
            RecommendationResult(
                id=str(item.get("id") or uuid.uuid4()),
                title=title,
                description=description,
                category=str(item.get("category") or "wellness"),
                duration_minutes=item.get("duration_minutes"),
                reason=str(item.get("reason") or "Suggested based on your conversation"),
                intervention_id=item.get("intervention_id"),
            )
        )
    return results


def _normalise_sources(raw_items: list[dict[str, Any]]) -> list[RetrievedDocument]:
    sources: list[RetrievedDocument] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        source = str(item.get("source") or "").strip()
        if not title or not source:
            continue
        sources.append(
            RetrievedDocument(
                document_id=item.get("document_id"),
                title=title,
                source=source,
                source_url=item.get("source_url"),
                category=item.get("category"),
                excerpt=item.get("excerpt"),
                score=item.get("score"),
            )
        )
    return sources


class OrchestrationService:
    """High-level coordinator executing the LangGraph workflow and persisting permitted turns."""

    def __init__(self, registry: AgentRegistry | None = None) -> None:
        self.registry = registry or AgentRegistry()
        self.graph = build_orchestration_graph(self.registry)

    def _prepare_context(
        self, db: Session, user: User, request: ChatRequest
    ) -> dict[str, Any]:
        return load_authorised_user_context(db, user, session_id=request.session_id)

    def _persist_turn(
        self,
        db: Session,
        user: User,
        request: ChatRequest,
        final_state: AgentState,
        persist_messages: bool,
    ) -> tuple[uuid.UUID, uuid.UUID, bool, datetime]:
        now = datetime.now(timezone.utc)
        if not persist_messages:
            return (
                request.session_id or uuid.uuid4(),
                uuid.uuid4(),
                False,
                now,
            )

        if request.session_id is not None:
            session_row = db.execute(
                select(ConversationSession).where(
                    ConversationSession.id == request.session_id,
                    ConversationSession.user_id == user.id,
                )
            ).scalar_one_or_none()
            if session_row is None:
                raise NotFoundError("Conversation session not found.")
        else:
            title_preview = request.message.strip().splitlines()[0][:60] or "Wellness Conversation"
            session_row = ConversationSession(
                user_id=user.id,
                title=title_preview,
                created_at=now,
                updated_at=now,
            )
            db.add(session_row)
            db.flush()

        user_msg = ConversationMessage(
            session_id=session_row.id,
            user_id=user.id,
            role="user",
            content=request.message,
            emotion=None,
            agents_used=[],
            safety_level=None,
            source_metadata={},
            created_at=now,
        )

        assistant_ts = datetime.now(timezone.utc)
        assistant_msg = ConversationMessage(
            session_id=session_row.id,
            user_id=user.id,
            role="assistant",
            content=final_state.get("final_response") or "",
            emotion=final_state.get("emotion"),
            agents_used=list(final_state.get("agents_used") or []),
            safety_level=final_state.get("risk_level") or "unknown",
            source_metadata={
                "sources": list(final_state.get("response_sources") or []),
                "intent": final_state.get("intent"),
            },
            created_at=assistant_ts,
        )
        session_row.updated_at = assistant_ts

        db.add(user_msg)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)
        return session_row.id, assistant_msg.id, True, assistant_msg.created_at

    async def process_message(
        self, db: Session, user: User, request: ChatRequest
    ) -> ChatResponse:
        settings = get_settings()
        if len(request.message) > settings.max_chat_message_length:
            raise ValidationAppError(
                f"Message exceeds maximum allowed length of {settings.max_chat_message_length} characters."
            )

        ctx_bundle = await run_in_threadpool(self._prepare_context, db, user, request)
        consent = ctx_bundle["consent"]

        initial_state: AgentState = {
            "user_id": str(user.id),
            "session_id": str(request.session_id) if request.session_id else "",
            "message": request.message,
            "conversation_history": ctx_bundle["conversation_history"],
            "user_context": ctx_bundle["user_context"],
            "mood_history": ctx_bundle["mood_history"],
            "assessment_history": ctx_bundle["assessment_history"],
            "journal_history": ctx_bundle["journal_history"],
            "intervention_history": ctx_bundle["intervention_history"],
            "current_preferences": ctx_bundle["current_preferences"],
            "request_context": dict(request.request_context or {}),
            "agent_results": {},
            "agents_used": [],
            "retrieved_documents": [],
            "recommendations": [],
            "response_sources": [],
            "errors": [],
        }

        final_state: AgentState = await self.graph.ainvoke(initial_state)

        persist_allowed = can_persist_conversation(consent)
        session_id, message_id, persisted, timestamp = await run_in_threadpool(
            self._persist_turn,
            db,
            user,
            request,
            final_state,
            persist_allowed,
        )

        risk_info = (final_state.get("agent_results") or {}).get("risk_detection") or {}
        safety = SafetyResult(
            level=str(final_state.get("risk_level") or "unknown"),
            requires_support=bool(final_state.get("requires_support", False)),
            recommended_route=str(risk_info.get("recommended_route") or "standard"),
            signals=[str(s) for s in (risk_info.get("signals") or [])],
        )

        req_ctx = final_state.get("request_context") or {}
        raw_sources = final_state.get("response_sources") or final_state.get("retrieved_documents") or []

        return ChatResponse(
            session_id=session_id,
            message_id=message_id,
            response=str(final_state.get("final_response") or ""),
            emotion=final_state.get("emotion"),
            agents_used=list(final_state.get("agents_used") or []),
            safety=safety,
            recommendations=_normalise_recommendations(final_state.get("recommendations") or []),
            timestamp=timestamp,
            sources=_normalise_sources(raw_sources),
            fallback_used=bool(req_ctx.get("fallback_used", False)),
            persisted=persisted,
            service_status={
                "agents": self.registry.get_status(),
                "errors": list(final_state.get("errors") or []),
            },
        )


def list_user_sessions(
    db: Session, user: User, *, limit: int = 20, offset: int = 0
) -> tuple[list[tuple[ConversationSession, int]], int]:
    """Return paginated user sessions and message counts."""
    total = (
        db.execute(
            select(func.count(ConversationSession.id)).where(
                ConversationSession.user_id == user.id
            )
        ).scalar_one()
        or 0
    )

    msg_count_subq = (
        select(
            ConversationMessage.session_id,
            func.count(ConversationMessage.id).label("msg_count"),
        )
        .group_by(ConversationMessage.session_id)
        .subquery()
    )

    rows = db.execute(
        select(
            ConversationSession,
            func.coalesce(msg_count_subq.c.msg_count, 0),
        )
        .outerjoin(msg_count_subq, ConversationSession.id == msg_count_subq.c.session_id)
        .where(ConversationSession.user_id == user.id)
        .order_by(ConversationSession.updated_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return [(row[0], int(row[1])) for row in rows], int(total)
