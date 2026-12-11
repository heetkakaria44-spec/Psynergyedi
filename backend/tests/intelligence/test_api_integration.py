"""Database and FastAPI integration tests using Heet's actual ORM models and app.main."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import get_current_user, hash_password
from app.database.base import Base
from app.database.models import (
    BehaviouralInsight,
    MoodEntry,
    User,
    UserPreference,
)
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def api_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        bind=engine,
    )

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    pw_hash = hash_password("StrongPass123!")

    db = TestingSession()
    user_a = User(id=user_a_id, name="User A", email="usera@example.com", password_hash=pw_hash)
    user_b = User(id=user_b_id, name="User B", email="userb@example.com", password_hash=pw_hash)
    db.add_all([user_a, user_b])
    db.add(
        UserPreference(
            user_id=user_a_id,
            memory_enabled=True,
            journal_analysis_enabled=False,
            checkin_enabled=True,
            preferred_interventions=["breathing"],
            wellness_goals=["stress"],
        )
    )
    db.commit()
    db.expunge_all()
    db.close()

    active_user_holder: dict[str, User | dict | None] = {"user": user_a}

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    def override_get_current_user():
        return active_user_holder["user"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    client = TestClient(app)
    try:
        yield client, TestingSession, active_user_holder, user_a, user_b
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)


def test_all_twelve_intelligence_routes_registered_in_openapi(api_env):
    client, _, _, _, _ = api_env
    openapi = client.get("/openapi.json").json()
    paths = openapi["paths"]

    expected_paths = [
        "/api/v1/assessments",
        "/api/v1/assessments/history",
        "/api/v1/assessments/{assessment_type}",
        "/api/v1/assessments/{assessment_type}/submit",
        "/api/v1/analytics/mood",
        "/api/v1/analytics/behaviour",
        "/api/v1/analytics/weekly-summary",
        "/api/v1/recommendations",
        "/api/v1/recommendations/{recommendation_id}/feedback",
        "/api/v1/checkins",
        "/api/v1/checkins/preferences",
    ]
    for path in expected_paths:
        assert path in paths, f"Missing OpenAPI route: {path}"


def test_assessment_api_lifecycle_and_isolation(api_env):
    client, _, active_user_holder, user_a, user_b = api_env

    assert client.get("/api/v1/assessments").status_code == 200
    assert client.get("/api/v1/assessments/phq9").status_code == 200

    # Boolean rejected with 422
    bad_resp = client.post("/api/v1/assessments/phq9/submit", json={"answers": [True] + [0] * 8})
    assert bad_resp.status_code == 422

    # Valid submission for User A
    ok_resp = client.post(
        "/api/v1/assessments/phq9/submit",
        json={"answers": [1, 1, 1, 1, 1, 0, 0, 0, 1]},
    )
    assert ok_resp.status_code == 200
    data = ok_resp.json()
    assert data["score"] == 6
    assert data["requires_support"] is True

    # User A sees 1 history item; User B sees 0
    assert len(client.get("/api/v1/assessments/history").json()["history"]) == 1
    active_user_holder["user"] = user_b
    assert len(client.get("/api/v1/assessments/history").json()["history"]) == 0

    # Unauthenticated (missing id) returns 401
    active_user_holder["user"] = {"id": None}
    assert client.get("/api/v1/assessments/history").status_code == 401
    active_user_holder["user"] = user_a


def test_analytics_api_empty_and_populated(api_env):
    client, SessionLocal, _, user_a, _ = api_env

    empty_mood = client.get("/api/v1/analytics/mood")
    assert empty_mood.status_code == 200
    assert empty_mood.json()["dates"] == []

    db = SessionLocal()
    for _ in range(3):
        db.add(
            MoodEntry(
                id=uuid.uuid4(),
                user_id=user_a.id,
                score=2,
                emotion="stressed",
                stress_level=5,
                sleep_hours=6.0,
                created_at=datetime.now(timezone.utc),
            )
        )
    db.commit()
    db.close()

    beh = client.get("/api/v1/analytics/behaviour")
    assert beh.status_code == 200
    assert len(beh.json()["patterns"]) >= 1

    # Refreshing should not duplicate BehaviouralInsight rows
    client.get("/api/v1/analytics/behaviour")
    db = SessionLocal()
    insight_count = db.query(BehaviouralInsight).filter_by(user_id=user_a.id).count()
    db.close()
    assert insight_count == len(beh.json()["patterns"])

    weekly = client.get("/api/v1/analytics/weekly-summary")
    assert weekly.status_code == 200
    assert weekly.json()["observations_count"] == 3


def test_recommendations_and_cross_user_feedback_prevention(api_env):
    client, _, active_user_holder, user_a, user_b = api_env

    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 200
    recs = resp.json()["recommendations"]
    assert len(recs) == 3
    assert "intervention_id" in recs[0]
    rec_id = recs[0]["id"]

    # Cross-user feedback must return 403
    active_user_holder["user"] = user_b
    forbidden = client.post(
        f"/api/v1/recommendations/{rec_id}/feedback",
        json={"helpful": True, "notes": "Not mine"},
    )
    assert forbidden.status_code == 403

    # Owner feedback succeeds
    active_user_holder["user"] = user_a
    ok = client.post(
        f"/api/v1/recommendations/{rec_id}/feedback",
        json={"helpful": True, "notes": "Very calming"},
    )
    assert ok.status_code == 200
    assert ok.json()["helpful"] is True

    # Invalid UUID returns 422
    assert (
        client.post("/api/v1/recommendations/not-a-uuid/feedback", json={"helpful": True}).status_code
        == 422
    )


def test_checkins_api_lifecycle(api_env):
    client, _, _, _, _ = api_env

    create_resp = client.post(
        "/api/v1/checkins",
        json={"mood_score": 3, "stress_level": 4, "notes": "Midterm prep"},
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["mood_score"] == 3

    pref_resp = client.patch(
        "/api/v1/checkins/preferences",
        json={"enabled": True, "frequency": "every_other_day"},
    )
    assert pref_resp.status_code == 200
    assert pref_resp.json()["frequency"] == "every_other_day"

    bad_pref = client.patch(
        "/api/v1/checkins/preferences",
        json={"enabled": True, "frequency": "hourly"},
    )
    assert bad_pref.status_code == 422

    list_resp = client.get("/api/v1/checkins")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["checkins"]) == 1
    assert list_resp.json()["preferences"]["frequency"] == "every_other_day"
