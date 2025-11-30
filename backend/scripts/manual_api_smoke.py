import json
import os
import uuid

import requests

BASE_URL = os.getenv("COGNISCOPE_BASE_URL", "http://127.0.0.1:8000")

def pretty_print(step: str, response: requests.Response) -> None:
    print(f"\n=== {step} ({response.status_code}) ===")
    try:
        print(json.dumps(response.json(), indent=2))
    except ValueError:
        print(response.text)


def ensure_success(response: requests.Response, expected: int) -> None:
    if response.status_code != expected:
        pretty_print("FAILED RESPONSE", response)
        raise SystemExit(f"Expected {expected} got {response.status_code} for {response.request.method} {response.request.url}")


def main() -> None:
    suffix = uuid.uuid4().hex[:6]
    user_payload = {
        "email": f"manual_{suffix}@example.com",
        "username": f"manualuser_{suffix}",
        "password": "ManualTest1!",
        "full_name": "Manual QA",
        "institution": "CogniScope QA Lab"
    }

    project_payload = {
        "name": "Manual QA Project",
        "description": "Created via manual_api_smoke.py",
        "is_public": True
    }

    # 1. Health check
    health_resp = requests.get(f"{BASE_URL}/health", timeout=10)
    ensure_success(health_resp, 200)
    pretty_print("Health", health_resp)

    # 2. Register user
    register_resp = requests.post(f"{BASE_URL}/api/auth/register", json=user_payload, timeout=10)
    ensure_success(register_resp, 201)
    pretty_print("Register", register_resp)

    # 3. Login user
    login_resp = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"username": user_payload["username"], "password": user_payload["password"]},
        timeout=10,
    )
    ensure_success(login_resp, 200)
    tokens = login_resp.json()
    pretty_print("Login", login_resp)

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 4. Create project
    project_resp = requests.post(
        f"{BASE_URL}/api/projects/",
        json=project_payload,
        headers=headers,
        timeout=10,
    )
    ensure_success(project_resp, 201)
    project = project_resp.json()
    pretty_print("Create Project", project_resp)

    # 5. List projects
    list_resp = requests.get(f"{BASE_URL}/api/projects/", headers=headers, timeout=10)
    ensure_success(list_resp, 200)
    pretty_print("List Projects", list_resp)

    # 6. Project detail
    detail_resp = requests.get(
        f"{BASE_URL}/api/projects/{project['id']}",
        headers=headers,
        timeout=10,
    )
    ensure_success(detail_resp, 200)
    pretty_print("Project Detail", detail_resp)

    print("\nManual API smoke test complete ✔")


if __name__ == "__main__":
    main()
