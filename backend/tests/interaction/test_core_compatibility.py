"""Compatibility tests verifying Amulya's endpoints integrate cleanly with Heet's core."""

from fastapi.testclient import TestClient


def test_central_router_registration_and_openapi(client: TestClient) -> None:
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    assert "/api/v1/mood" in paths
    assert "/api/v1/mood/summary" in paths
    assert "/api/v1/journal" in paths
    assert "/api/v1/journal/{entry_id}" in paths
    assert "/api/v1/dashboard" in paths


def test_end_to_end_auth_preferences_memory_disabled_chat_and_interaction(
    client: TestClient,
) -> None:
    # 1. Register synthetic user through real auth router
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Compat User",
            "email": "compat@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Retrieve nested profile & preferences (opt-in flags default False)
    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    me_body = me.json()
    assert me_body["onboarding_completed"] is False
    assert me_body["preferences"]["memory_enabled"] is False
    assert me_body["preferences"]["journal_analysis_enabled"] is False
    assert me_body["preferences"]["checkin_enabled"] is False

    # 3. Complete onboarding with memory_enabled=False
    updated = client.patch(
        "/api/v1/users/me",
        json={
            "onboarding_completed": True,
            "preferred_name": "Compat",
            "wellness_goals": ["Sleep & daily routine consistency"],
            "memory_enabled": False,
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["onboarding_completed"] is True
    assert updated.json()["preferences"]["preferred_name"] == "Compat"

    # 4. Memory-disabled chat returns persisted=False and no saved session
    chat_res = client.post(
        "/api/v1/chat/message",
        json={"message": "Feeling tired today", "session_id": None},
        headers=headers,
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert chat_data["persisted"] is False
    assert isinstance(chat_data["agents_used"], list)

    sessions_res = client.get("/api/v1/chat/sessions", headers=headers)
    assert sessions_res.status_code == 200
    assert sessions_res.json() == {"sessions": [], "total": 0}

    # 5. Access journal even when journal_analysis_enabled=False
    j_res = client.post(
        "/api/v1/journal",
        json={"title": "Consent Check", "content": "Private journal still works."},
        headers=headers,
    )
    assert j_res.status_code == 201
    assert len(client.get("/api/v1/journal", headers=headers).json()) == 1

    # 6. Dashboard reflects updated preferred_name and empty analytics safely
    dash = client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["user"]["name"] == "Compat"
    assert dash.json()["mood_summary"]["total_entries"] == 0
