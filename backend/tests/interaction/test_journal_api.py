"""Tests for private digital journal CRUD API endpoints using canonical models and JWT auth."""

from fastapi.testclient import TestClient

from app.database.models import User
from tests.interaction.conftest import auth_headers


def test_journal_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/journal").status_code == 401
    assert client.post("/api/v1/journal", json={"title": "T", "content": "C"}).status_code == 401


def test_journal_crud_and_search(client: TestClient, users: dict[str, User]) -> None:
    headers = auth_headers(users["a"])

    created = client.post(
        "/api/v1/journal",
        json={
            "title": "Evening reflection",
            "content": "Completed project milestones and took a mindful walk.",
            "emotion": "Calm",
        },
        headers=headers,
    )
    assert created.status_code == 201
    entry = created.json()
    entry_id = entry["id"]
    assert entry["title"] == "Evening reflection"
    assert entry["emotion"] == "calm"

    listed = client.get("/api/v1/journal?search=mindful", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/v1/journal/{entry_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == entry_id

    updated = client.patch(
        f"/api/v1/journal/{entry_id}",
        json={"title": "Updated evening reflection", "emotion": "grounded"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated evening reflection"
    assert updated.json()["emotion"] == "grounded"

    deleted = client.delete(f"/api/v1/journal/{entry_id}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/journal/{entry_id}", headers=headers).status_code == 404


def test_journal_cross_user_access_prevented(client: TestClient, users: dict[str, User]) -> None:
    created = client.post(
        "/api/v1/journal",
        json={"title": "Private note", "content": "Only for user A"},
        headers=auth_headers(users["a"]),
    )
    entry_id = created.json()["id"]

    other_headers = auth_headers(users["b"])
    assert client.get("/api/v1/journal", headers=other_headers).json() == []
    assert client.get(f"/api/v1/journal/{entry_id}", headers=other_headers).status_code == 404
    assert (
        client.patch(
            f"/api/v1/journal/{entry_id}",
            json={"title": "Tampered"},
            headers=other_headers,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/journal/{entry_id}", headers=other_headers).status_code == 404
