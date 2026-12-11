"""Conversational chat and session management endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts.schemas import (
    ChatRequest,
    ChatResponse,
    SessionDetailResponse,
    SessionListResponse,
    SessionMessageItem,
    SessionSummary,
)
from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.database.models import ConversationMessage, ConversationSession, User
from app.database.session import get_db
from app.orchestration.service import OrchestrationService, list_user_sessions

router = APIRouter(prefix="/chat", tags=["Chat"])

_default_service = OrchestrationService()


def get_orchestration_service() -> OrchestrationService:
    """Dependency provider for the central LangGraph OrchestrationService."""
    return _default_service


@router.post(
    "/message",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Process a user message through the central LangGraph multi-agent workflow",
)
async def send_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    service: OrchestrationService = Depends(get_orchestration_service),
) -> ChatResponse:
    return await service.process_message(db=db, user=current_user, request=payload)


@router.get(
    "/sessions",
    response_model=SessionListResponse,
    status_code=status.HTTP_200_OK,
    summary="List conversation sessions owned by the authenticated user",
)
async def list_sessions(
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionListResponse:
    rows, total = await run_in_threadpool(
        list_user_sessions, db, current_user, limit=limit, offset=offset
    )
    summaries = [
        SessionSummary(
            id=session_row.id,
            title=session_row.title,
            created_at=session_row.created_at,
            updated_at=session_row.updated_at,
            message_count=msg_count,
        )
        for session_row, msg_count in rows
    ]
    return SessionListResponse(sessions=summaries, total=total)


def _fetch_session_detail(
    db: Session, user: User, session_id: uuid.UUID, max_messages: int
) -> SessionDetailResponse:
    session_row = db.execute(
        select(ConversationSession).where(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user.id,
        )
    ).scalar_one_or_none()
    if session_row is None:
        raise NotFoundError("Conversation session not found.")

    messages = (
        db.execute(
            select(ConversationMessage)
            .where(
                ConversationMessage.session_id == session_id,
                ConversationMessage.user_id == user.id,
            )
            .order_by(ConversationMessage.created_at.asc())
            .limit(max_messages)
        )
        .scalars()
        .all()
    )

    return SessionDetailResponse(
        id=session_row.id,
        title=session_row.title,
        created_at=session_row.created_at,
        updated_at=session_row.updated_at,
        messages=[SessionMessageItem.model_validate(m) for m in messages],
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve ordered messages for an authenticated user's session",
)
async def get_session_detail(
    session_id: uuid.UUID,
    limit: int = Query(default=100, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionDetailResponse:
    return await run_in_threadpool(_fetch_session_detail, db, current_user, session_id, limit)


def _delete_user_session(db: Session, user: User, session_id: uuid.UUID) -> None:
    session_row = db.execute(
        select(ConversationSession).where(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user.id,
        )
    ).scalar_one_or_none()
    if session_row is None:
        raise NotFoundError("Conversation session not found.")
    db.delete(session_row)
    db.commit()


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete an authorised conversation session and its messages",
)
async def delete_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    await run_in_threadpool(_delete_user_session, db, current_user, session_id)
    return {"detail": "Conversation session deleted successfully."}
