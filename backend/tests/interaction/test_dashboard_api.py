"""Tests for authenticated dashboard aggregation endpoint."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database.models import (
    AssessmentResult,
    BehaviouralInsight,
    CheckIn,
    JournalEntry,
    MoodEntry,
    Recommendation,
    User,
    UserPreference,
)


def _auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {user.id}"}


def test_dashboard_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/dashboard").status_code == 401


def test_empty_dashboard(client: TestClient, users: dict[str, User]) -> None:
    res = client.get("/api/v1/dashboard", headers=_auth(users["a"]))
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["name"] == "Amulya Test"
    assert data["mood_summary"]["total_entries"] == 0
    assert data["mood_history"] == []
    assert data["weekly_insights"] == []
    assert data["recent_journal_entries"] == []
    assert data["recent_assessments"] == []
    assert data["recommendations"] == []
    assert data["checkin_status"]["completed_today"] is False


def test_populated_dashboard_respects_ownership(
    client: TestClient,
    db_session: Session,
    users: dict[str, User],
) -> None:
    user_a = users["a"]
    user_b = users["b"]

    db_session.add(
        UserPreference(
            user_id=user_a.id,
            onboarding_completed=True,
            preferred_name="Ami",
            journal_analysis_enabled=True,
            checkin_enabled=True,
        )
    )
    db_session.add(
        MoodEntry(
            user_id=user_a.id,
            score=4,
            emotion="calm",
            sleep_hours=7.5,
            stress_level=2,
        )
    )
    db_session.add(
        MoodEntry(
            user_id=user_b.id,
            score=1,
            emotion="overwhelmed",
        )
    )
    db_session.add(
        JournalEntry(
            user_id=user_a.id,
            title="Morning intent",
            content="Focus on steady pacing today.",
            emotion="calm",
        )
    )
    db_session.add(
        AssessmentResult(
            user_id=user_a.id,
            assessment_type="phq9",
            score=4,
            severity="minimal",
            requires_support=False,
        )
    )
    db_session.add(
        BehaviouralInsight(
            user_id=user_a.id,
            category="sleep",
            title="Consistent rest",
            summary="Sleep duration aligned with calmer mood check-ins.",
        )
    )
    db_session.add(
        Recommendation(
            user_id=user_a.id,
            title="Box breathing",
            description="4-4-4-4 paced breathing",
            category="breathing",
            duration_minutes=5,
            reason="Supports calm focus",
        )
    )
    db_session.add(CheckIn(user_id=user_a.id, notes="Checked in"))
    db_session.commit()

    res = client.get("/api/v1/dashboard", headers=_auth(user_a))
    assert res.status_code == 200
    data = res.json()

    assert data["user"]["name"] == "Ami"
    assert data["mood_summary"]["total_entries"] == 1
    assert len(data["mood_history"]) == 1
    assert len(data["weekly_insights"]) == 1
    assert len(data["recent_journal_entries"]) == 1
    assert len(data["recent_assessments"]) == 1
    assert len(data["recommendations"]) == 1
    assert data["checkin_status"]["completed_today"] is True
    assert data["checkin_status"]["journal_analysis_enabled"] is True
