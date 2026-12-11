"""Database and FastAPI integration tests using an isolated SQLite DB and mocked auth."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Uuid, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import analytics as analytics_api
from app.api import assessments as assessments_api
from app.api import checkins as checkins_api
from app.api import recommendations as recommendations_api

TestBase = declarative_base()


class TestUserPreference(TestBase):
    __tablename__ = "user_preferences"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    memory_enabled = Column(Boolean, default=True)
    journal_analysis_consent = Column(Boolean, default=False)
    preferred_categories = Column(JSON, default=list)
    wellness_goals = Column(JSON, default=list)
    checkin_enabled = Column(Boolean, default=True)
    checkin_preferences = Column(JSON, default=dict)


class TestMoodEntry(TestBase):
    __tablename__ = "mood_entries"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    score = Column(Integer, nullable=False)
    emotion = Column(String, nullable=True)
    stress_level = Column(Integer, nullable=True)
    sleep_hours = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestJournalEntry(TestBase):
    __tablename__ = "journal_entries"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    emotion = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestAssessmentResult(TestBase):
    __tablename__ = "assessment_results"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    assessment_type = Column(String, nullable=False)
    answers = Column(JSON, nullable=False)
    score = Column(Integer, nullable=False)
    severity = Column(String, nullable=False)
    interpretation = Column(String, nullable=False)
    requires_support = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestBehaviouralInsight(TestBase):
    __tablename__ = "behavioural_insights"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    insight_type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    supporting_data = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestInterventionRecord(TestBase):
    __tablename__ = "intervention_records"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestRecommendation(TestBase):
    __tablename__ = "recommendations"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    category = Column(String, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    reason = Column(String, nullable=False)
    helpful = Column(Boolean, nullable=True)
    feedback_notes = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class TestCheckIn(TestBase):
    __tablename__ = "checkins"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid, nullable=False, index=True)
    mood_score = Column(Integer, nullable=False)
    stress_level = Column(Integer, nullable=False)
    notes = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


@pytest.fixture()
def api_env(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestBase.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Wire test ORM models into API modules before Heet's models are merged
    monkeypatch.setattr(assessments_api, "AssessmentResult", TestAssessmentResult)
    monkeypatch.setattr(analytics_api, "MoodEntry", TestMoodEntry)
    monkeypatch.setattr(analytics_api, "AssessmentResult", TestAssessmentResult)
    monkeypatch.setattr(analytics_api, "JournalEntry", TestJournalEntry)
    monkeypatch.setattr(analytics_api, "BehaviouralInsight", TestBehaviouralInsight)
    monkeypatch.setattr(analytics_api, "InterventionRecord", TestInterventionRecord)
    monkeypatch.setattr(analytics_api, "UserPreference", TestUserPreference)
    monkeypatch.setattr(recommendations_api, "MoodEntry", TestMoodEntry)
    monkeypatch.setattr(recommendations_api, "Recommendation", TestRecommendation)
    monkeypatch.setattr(recommendations_api, "UserPreference", TestUserPreference)
    monkeypatch.setattr(checkins_api, "CheckIn", TestCheckIn)
    monkeypatch.setattr(checkins_api, "UserPreference", TestUserPreference)

    active_user = {"id": uuid.uuid4()}

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    def override_get_current_user():
        return active_user

    app = FastAPI()
    app.include_router(assessments_api.router, prefix="/api/v1")
    app.include_router(analytics_api.router, prefix="/api/v1")
    app.include_router(recommendations_api.router, prefix="/api/v1")
    app.include_router(checkins_api.router, prefix="/api/v1")

    for mod in (assessments_api, analytics_api, recommendations_api, checkins_api):
        app.dependency_overrides[mod.get_db] = override_get_db
        app.dependency_overrides[mod.get_current_user] = override_get_current_user

    client = TestClient(app)
    return client, TestingSession, active_user


def test_assessment_api_lifecycle_and_isolation(api_env):
    client, _, active_user = api_env
    user_a = active_user["id"]
    user_b = uuid.uuid4()

    # List & get definition
    assert client.get("/api/v1/assessments").status_code == 200
    assert client.get("/api/v1/assessments/phq9").status_code == 200

    # Invalid submission (boolean & wrong count)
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
    active_user["id"] = user_b
    assert len(client.get("/api/v1/assessments/history").json()["history"]) == 0

    # Unauthenticated (missing id) returns 401
    active_user["id"] = None
    assert client.get("/api/v1/assessments/history").status_code == 401
    active_user["id"] = user_a


def test_analytics_api_empty_and_populated(api_env):
    client, SessionLocal, active_user = api_env

    # Empty history
    empty_mood = client.get("/api/v1/analytics/mood")
    assert empty_mood.status_code == 200
    assert empty_mood.json()["dates"] == []

    # Populate 3 mood entries with high stress
    db = SessionLocal()
    for i in range(3):
        db.add(
            TestMoodEntry(
                id=uuid.uuid4(),
                user_id=active_user["id"],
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
    insight_count = db.query(TestBehaviouralInsight).filter_by(user_id=active_user["id"]).count()
    db.close()
    assert insight_count == len(beh.json()["patterns"])

    weekly = client.get("/api/v1/analytics/weekly-summary")
    assert weekly.status_code == 200
    assert weekly.json()["observations_count"] == 3


def test_recommendations_and_cross_user_feedback_prevention(api_env):
    client, _, active_user = api_env
    user_a = active_user["id"]
    user_b = uuid.uuid4()

    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 200
    recs = resp.json()["recommendations"]
    assert len(recs) == 3
    rec_id = recs[0]["id"]

    # Cross-user feedback must return 403
    active_user["id"] = user_b
    forbidden = client.post(
        f"/api/v1/recommendations/{rec_id}/feedback",
        json={"helpful": True, "notes": "Not mine"},
    )
    assert forbidden.status_code == 403

    # Owner feedback succeeds
    active_user["id"] = user_a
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
    client, _, _ = api_env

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
