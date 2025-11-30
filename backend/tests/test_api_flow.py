import uuid

import pytest


@pytest.mark.asyncio
async def test_health_endpoint(async_client):
    response = await async_client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["app"] == "CogniScope"
    assert payload["chroma"]["status"] == "connected"


@pytest.mark.asyncio
async def test_auth_and_project_happy_path(async_client):
    suffix = uuid.uuid4().hex[:6]
    email = f"tester_{suffix}@example.com"
    username = f"tester_{suffix}"
    password = "Str0ngPass!"

    register_payload = {
        "email": email,
        "username": username,
        "password": password,
        "full_name": "PyTest User",
        "institution": "PyTest Lab"
    }

    register_response = await async_client.post("/api/auth/register", json=register_payload)
    assert register_response.status_code == 201
    created_user = register_response.json()
    assert created_user["email"] == email

    login_response = await async_client.post(
        "/api/auth/login",
        json={"username": username, "password": password}
    )
    assert login_response.status_code == 200
    tokens = login_response.json()
    assert {"access_token", "refresh_token", "token_type"}.issubset(tokens.keys())

    auth_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    project_payload = {
        "name": "Literature Review",
        "description": "Pytest project flow",
        "is_public": True
    }

    project_response = await async_client.post(
        "/api/projects/",
        json=project_payload,
        headers=auth_headers
    )
    assert project_response.status_code == 201
    project_data = project_response.json()
    assert project_data["name"] == project_payload["name"]

    list_response = await async_client.get("/api/projects/", headers=auth_headers)
    assert list_response.status_code == 200
    projects = list_response.json()
    assert len(projects) == 1
    assert projects[0]["document_count"] == 0
    assert projects[0]["member_count"] == 1

    detail_response = await async_client.get(
        f"/api/projects/{project_data['id']}",
        headers=auth_headers
    )
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["id"] == project_data["id"]
    assert detail["owner_id"] == created_user["id"]
