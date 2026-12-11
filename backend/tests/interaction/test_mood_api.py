"""Tests for mood tracking API endpoints and descriptive statistics."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database.models import MoodEntry, User


def _auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {user.id}"}


def test_mood_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/mood").status_code == 401
    assert client.post("/api/v1/mood", json={"score": 3, "emotion": "calm"}).status_code == 401
    assert client.get("/api/v1/mood/summary").status_code == 401


def test_valid_mood_submission_and_history(client: TestClient, users: dict[str, User]) -> None:
    headers = _auth(users["a"])
    res = client.post(
        "/api/v1/mood",
        json={
            "score": 4,
            "emotion": "Calm",
            "notes": "Steady evening walk",
            "sleep_hours": 7.5,
            "stress_level": 2,
        },
        headers=headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["score"] == 4
    assert body["emotion"] == "calm"
    assert body["sleep_hours"] == 7.5
    assert body["stress_level"] == 2
    assert body["user_id"] == str(users["a"].id)

    history = client.get("/api/v1/mood", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["id"] == body["id"]


def test_invalid_mood_validation(client: TestClient, users: dict[str, User]) -> None:
    headers = _auth(users["a"])
    assert client.post("/api/v1/mood", json={"score": 0, "emotion": "sad"}, headers=headers).status_code == 422
    assert client.post("/api/v1/mood", json={"score": 6, "emotion": "happy"}, headers=headers).status_code == 422
    assert (
        client.post(
            "/api/v1/mood",
            json={"score": 3, "emotion": "stressed", "stress_level": 6},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/mood",
            json={"score": 3, "emotion": "tired", "sleep_hours": 25},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/mood",
            json={"score": 3, "emotion": "tired", "sleep_hours": -1},
            headers=headers,
        ).status_code
        == 422
    )
    assert client.post("/api/v1/mood", json={"score": 3, "emotion": "   "}, headers=headers).status_code == 422


def test_mood_summary_empty_and_missing_values(
    client: TestClient,
    users: dict[str, User],
) -> None:
    headers = _auth(users["a"])
    empty_res = client.get("/api/v1/mood/summary", headers=headers)
    assert empty_res.status_code == 200
    assert empty_res.json() == {
        "total_entries": 0,
        "average_mood": None,
        "average_stress": None,
        "average_sleep_hours": None,
        "emotion_counts": {},
        "latest_entry": None,
    }

    # Entry 1 has all fields; Entry 2 omits sleep_hours and stress_level.
    client.post(
        "/api/v1/mood",
        json={"score": 4, "emotion": "calm", "sleep_hours": 8, "stress_level": 2},
        headers=headers,
    )
    client.post(
        "/api/v1/mood",
        json={"score": 2, "emotion": "stressed"},
        headers=headers,
    )

    summary = client.get("/api/v1/mood/summary", headers=headers).json()
    assert summary["total_entries"] == 2
    assert summary["average_mood"] == 3.0
    # Missing observations must NOT be treated as 0.
    assert summary["average_stress"] == 2.0
    assert summary["average_sleep_hours"] == 8.0
    assert summary["emotion_counts"] == {"calm": 1, "stressed": 1}
    assert summary["latest_entry"]["emotion"] == "stressed"


def test_mood_date_filtering_and_user_isolation(
    client: TestClient,
    db_session: Session,
    users: dict[str, User],
) -> None:
    now = datetime.now(timezone.utc)
    old_entry = MoodEntry(
        user_id=users["a"].id,
        score=2,
        emotion="anxious",
        created_at=now - timedelta(days=10),
    )
    recent_entry = MoodEntry(
        user_id=users["a"].id,
        score=5,
        emotion="hopeful",
        created_at=now - timedelta(days=1),
    )
    other_user_entry = MoodEntry(
        user_id=users["b"].id,
        score=1,
        emotion="low",
        created_at=now,
    )
    db_session.add_all([old_entry, recent_entry, other_user_entry])
    db_session.commit()

    start_str = (now - timedelta(days=3)).date().isoformat()
    res = client.get(f"/api/v1/mood?start_date={start_str}", headers=_auth(users["a"]))
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    assert items[0]["emotion"] == "hopeful"
