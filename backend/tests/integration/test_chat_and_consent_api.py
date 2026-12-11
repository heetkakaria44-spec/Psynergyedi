"""Conversation API, consent boundary, session isolation, and health endpoint tests."""

from __future__ import annotations

import uuid

from app.api.chat import get_orchestration_service
from app.contracts.agent import AgentState
from app.database.models import ConversationMessage, JournalEntry
from app.orchestration.registry import AgentRegistry
from app.orchestration.service import OrchestrationService


def _register_and_auth(client, email: str, name: str = "User") -> tuple[dict[str, str], str]:
    res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "ValidPassword123!"},
    )
    assert res.status_code == 201
    body = res.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]["id"]


def _build_test_service(captured_states: list[AgentState] | None = None) -> OrchestrationService:
    def risk_ok(state: AgentState) -> dict:
        if captured_states is not None:
            captured_states.append(dict(state))
        return {
            "risk_level": "low",
            "requires_support": False,
            "agent_results": {"risk_detection": {"signals": [], "recommended_route": "standard"}},
        }

    def emotional_ok(_state: AgentState) -> dict:
        return {
            "emotion": "stress",
            "agent_results": {
                "emotional_support": {
                    "response": "It makes sense that workload feels stressful. Let's break it down."
                }
            },
        }

    registry = AgentRegistry(
        overrides={
            "risk_detection": risk_ok,
            "emotional_support": emotional_ok,
        },
        isolated=True,
    )
    return OrchestrationService(registry=registry)


def test_chat_persistence_consent_and_session_isolation(client, db_session) -> None:
    app = client.app
    captured_states: list[AgentState] = []
    app.dependency_overrides[get_orchestration_service] = lambda: _build_test_service(
        captured_states
    )

    headers_a, user_a_id = _register_and_auth(client, "alice@example.com", "Alice")
    headers_b, _user_b_id = _register_and_auth(client, "bob@example.com", "Bob")

    # Add a private journal entry for Alice while journal_analysis_enabled=False
    db_session.add(
        JournalEntry(
            user_id=uuid.UUID(user_a_id),
            title="Private Note",
            content="Sensitive personal reflection",
            emotion="neutral",
        )
    )
    db_session.commit()

    # 1. With memory_enabled=False (default), chat responds but does NOT persist messages
    res_ephemeral = client.post(
        "/api/v1/chat/message",
        headers=headers_a,
        json={"message": "I am feeling stressed about deadlines.", "session_id": None},
    )
    assert res_ephemeral.status_code == 200
    body_ephemeral = res_ephemeral.json()
    assert body_ephemeral["persisted"] is False
    assert body_ephemeral["agents_used"] == ["risk_detection", "emotional_support"]
    assert body_ephemeral["safety"]["level"] == "low"
    assert db_session.query(ConversationMessage).count() == 0
    # Journal analysis disabled -> journal_history NOT passed to agents
    assert captured_states[-1]["journal_history"] == []

    # 2. Enable memory_enabled and journal_analysis_enabled
    patch_res = client.patch(
        "/api/v1/users/me",
        headers=headers_a,
        json={"memory_enabled": True, "journal_analysis_enabled": True},
    )
    assert patch_res.status_code == 200

    res_persisted = client.post(
        "/api/v1/chat/message",
        headers=headers_a,
        json={"message": "Please help me organise my study week.", "session_id": None},
    )
    assert res_persisted.status_code == 200
    body_persisted = res_persisted.json()
    assert body_persisted["persisted"] is True
    session_id = body_persisted["session_id"]
    assert len(captured_states[-1]["journal_history"]) == 1

    # Follow-up in same session includes prior conversation history
    res_followup = client.post(
        "/api/v1/chat/message",
        headers=headers_a,
        json={"message": "Thank you, what should I tackle first?", "session_id": session_id},
    )
    assert res_followup.status_code == 200
    assert len(captured_states[-1]["conversation_history"]) == 2

    # List and detail sessions for Alice
    list_res = client.get("/api/v1/chat/sessions", headers=headers_a)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["sessions"][0]["message_count"] == 4

    detail_res = client.get(f"/api/v1/chat/sessions/{session_id}", headers=headers_a)
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 4

    # Cross-user access prevention: Bob cannot read, append to, or delete Alice's session
    assert client.get(f"/api/v1/chat/sessions/{session_id}", headers=headers_b).status_code == 404
    assert (
        client.post(
            "/api/v1/chat/message",
            headers=headers_b,
            json={"message": "Hijack", "session_id": session_id},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/chat/sessions/{session_id}", headers=headers_b).status_code == 404

    # Alice can delete her own session
    del_res = client.delete(f"/api/v1/chat/sessions/{session_id}", headers=headers_a)
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/chat/sessions/{session_id}", headers=headers_a).status_code == 404


def test_chat_validation_and_health_status(client, monkeypatch) -> None:
    headers, _ = _register_and_auth(client, "val@example.com", "Validator")

    # Empty / whitespace message rejected with 422
    assert (
        client.post("/api/v1/chat/message", headers=headers, json={"message": "   "}).status_code
        == 422
    )
    # Oversized message rejected with 422
    assert (
        client.post(
            "/api/v1/chat/message",
            headers=headers,
            json={"message": "x" * 5000},
        ).status_code
        == 422
    )
    # Unknown session UUID rejected with 404
    assert (
        client.post(
            "/api/v1/chat/message",
            headers=headers,
            json={"message": "Hello", "session_id": str(uuid.uuid4())},
        ).status_code
        == 404
    )

    # Health check reports database_connected=False -> 503 unhealthy when DB is unavailable
    monkeypatch.setattr(
        "app.main.check_database_connection",
        lambda: (False, "Database connection unavailable"),
    )
    health_res = client.get("/health")
    assert health_res.status_code == 503
    health_body = health_res.json()
    assert health_body["status"] == "unhealthy"
    assert health_body["database_connected"] is False
    assert "app.api.auth" in health_body["registered_routers"]
    assert "app.api.users" in health_body["registered_routers"]
    assert "app.api.chat" in health_body["registered_routers"]

    api_health_res = client.get("/api/v1/health")
    assert api_health_res.status_code == 503

    # Health check reports database_connected=True -> 200 (degraded while teammate routers pending)
    monkeypatch.setattr("app.main.check_database_connection", lambda: (True, None))
    ok_res = client.get("/api/v1/health")
    assert ok_res.status_code == 200
    assert ok_res.json()["database_connected"] is True
    assert ok_res.json()["status"] in {"healthy", "degraded"}
