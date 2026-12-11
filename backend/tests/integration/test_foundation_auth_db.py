"""Tests for authentication, user profile, consent defaults, and shared DB/contract exports."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.contracts.agent import AGENT_IDS, AgentState
from app.core.security import create_access_token, hash_password, verify_password
from app.database.models import (
    AssessmentResult,
    BehaviouralInsight,
    CheckIn,
    ConversationMessage,
    ConversationSession,
    InterventionRecord,
    JournalEntry,
    KnowledgeDocument,
    KnowledgeEmbedding,
    MoodEntry,
    Recommendation,
    User,
    UserPreference,
)


def test_canonical_models_and_contract_exports() -> None:
    expected_models = {
        User,
        UserPreference,
        ConversationSession,
        ConversationMessage,
        MoodEntry,
        JournalEntry,
        AssessmentResult,
        BehaviouralInsight,
        InterventionRecord,
        Recommendation,
        CheckIn,
        KnowledgeDocument,
        KnowledgeEmbedding,
    }
    assert len(expected_models) == 13
    assert len(AGENT_IDS) == 7
    state: AgentState = {"message": "hello", "agents_used": []}
    assert state["message"] == "hello"


def test_password_hashing_uses_argon2_and_verifies() -> None:
    hashed = hash_password("StrongPassword123!")
    assert hashed.startswith("$argon2")
    assert "StrongPassword123!" not in hashed
    assert verify_password("StrongPassword123!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_register_login_profile_and_consent_defaults(client, db_session) -> None:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Synthetic Tester",
            "email": "Tester@Example.com ",
            "password": "SyntheticPassword123!",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_body = reg_res.json()
    assert reg_body["token_type"] == "bearer"
    assert reg_body["access_token"]
    assert reg_body["user"]["email"] == "tester@example.com"
    assert "password" not in reg_body["user"]
    assert "password_hash" not in reg_body["user"]

    # Duplicate email rejected with 409
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Duplicate",
            "email": "tester@example.com",
            "password": "AnotherPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # Login succeeds with normalised email
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "TESTER@example.com", "password": "SyntheticPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong password returns generic 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "tester@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Profile & default consent flags are all disabled
    me_res = client.get("/api/v1/users/me", headers=headers)
    assert me_res.status_code == 200
    me = me_res.json()
    assert me["onboarding_completed"] is False
    prefs = me["preferences"]
    assert prefs["memory_enabled"] is False
    assert prefs["journal_analysis_enabled"] is False
    assert prefs["external_ai_consent"] is False
    assert prefs["voice_processing_consent"] is False
    assert prefs["checkin_enabled"] is False

    # Update preferences (both top-level and nested supported)
    patch_res = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "onboarding_completed": True,
            "preferred_name": "Alex",
            "wellness_goals": ["stress_management"],
            "memory_enabled": True,
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["onboarding_completed"] is True
    assert updated["preferences"]["preferred_name"] == "Alex"
    assert updated["preferences"]["memory_enabled"] is True
    assert updated["preferences"]["journal_analysis_enabled"] is False


def test_token_rejection_and_account_deletion_preserves_knowledge(client, db_session) -> None:
    # Seed a shared knowledge document
    doc = KnowledgeDocument(
        external_id="kb-stress-001",
        title="Box Breathing",
        source="PSYNERGY Wellness Reference",
        category="stress_management",
        content="Inhale 4s, hold 4s, exhale 4s, hold 4s.",
        document_metadata={"license": "CC-BY-4.0"},
    )
    db_session.add(doc)
    db_session.flush()
    db_session.add(
        KnowledgeEmbedding(
            document_id=doc.id,
            chunk_text="Inhale 4s, hold 4s, exhale 4s, hold 4s.",
            embedding=[0.0] * 384,
            chunk_index=0,
            embedding_metadata={},
        )
    )
    db_session.commit()

    # Missing/invalid/expired tokens rejected
    assert client.get("/api/v1/users/me").status_code == 401
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code
        == 401
    )

    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Delete Me",
            "email": "delete@example.com",
            "password": "DeletePassword123!",
        },
    )
    user_id = reg_res.json()["user"]["id"]
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    expired_token = create_access_token(user_id, expires_delta=timedelta(minutes=-5))
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code
        == 401
    )

    # Delete account
    del_res = client.delete("/api/v1/users/me", headers=headers)
    assert del_res.status_code == 200

    # Deleted user cannot reuse token or log in
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "delete@example.com", "password": "DeletePassword123!"},
        ).status_code
        == 401
    )

    # Shared knowledge documents and embeddings remain intact
    remaining_docs = db_session.execute(select(KnowledgeDocument)).scalars().all()
    assert len(remaining_docs) == 1
