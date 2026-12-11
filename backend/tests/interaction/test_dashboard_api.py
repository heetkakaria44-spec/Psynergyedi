"""Tests for authenticated dashboard aggregation endpoint against canonical models."""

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
from tests.interaction.conftest import auth_headers


def test_dashboard_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/dashboard").status_code == 401


def test_empty_dashboard(client: TestClient, users: dict[str, User]) -> None:
    res = client.get("/api/v1/dashboard", headers=auth_headers(users["a"]))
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
    assert data["checkin_status"]["enabled"] is False


def test_populated_dashboard_with_canonical_behavioural_insight(
    client: TestClient,
    db_session: Session,
    users: dict[str, User],
) -> None:
    user_a = users["a"]
    user_b = users["b"]

    prefs = db_session.query(UserPreference).filter(UserPreference.user_id == user_a.id).first()
    assert prefs is not None
    prefs.onboarding_completed = True
    prefs.preferred_name = "Ami"
    prefs.journal_analysis_enabled = True
    prefs.checkin_enabled = True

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
            answers=[0, 1, 0, 1, 0, 1, 0, 1, 0],
            score=4,
            severity="minimal",
            interpretation="Minimal mood symptoms observed in self-screening.",
            requires_support=False,
        )
    )
    db_session.add(
        BehaviouralInsight(
            user_id=user_a.id,
            insight_type="sleep_correlation",
            title="Consistent rest",
            description="Sleep duration aligned with calmer mood check-ins.",
            supporting_data={"avg_sleep": 7.5},
        )
    )
    db_session.add(
        Recommendation(
            user_id=user_a.id,
            title="Box breathing",
            description="4-4-4-4 paced breathing",
            category="breathing",
            duration_minutes=None,
            reason="Supports calm focus",
        )
    )
    db_session.add(CheckIn(user_id=user_a.id, notes="Checked in"))
    db_session.commit()

    res = client.get("/api/v1/dashboard", headers=auth_headers(user_a))
    assert res.status_code == 200
    data = res.json()

    assert data["user"]["name"] == "Ami"
    assert data["mood_summary"]["total_entries"] == 1
    assert len(data["mood_history"]) == 1
    assert len(data["weekly_insights"]) == 1

    insight = data["weekly_insights"][0]
    assert insight["insight_type"] == "sleep_correlation"
    assert insight["category"] == "sleep_correlation"
    assert insight["description"] == "Sleep duration aligned with calmer mood check-ins."
    assert insight["summary"] == "Sleep duration aligned with calmer mood check-ins."
    assert insight["supporting_data"] == {"avg_sleep": 7.5}

    assert len(data["recent_journal_entries"]) == 1
    assert len(data["recent_assessments"]) == 1
    assert data["recent_assessments"][0]["interpretation"] == "Minimal mood symptoms observed in self-screening."
    assert len(data["recommendations"]) == 1
    assert data["recommendations"][0]["duration_minutes"] is None
    assert data["checkin_status"]["completed_today"] is True
    assert data["checkin_status"]["journal_analysis_enabled"] is True
    assert data["checkin_status"]["enabled"] is True
