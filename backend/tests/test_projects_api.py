from __future__ import annotations

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _token(client: TestClient, email: str, password: str) -> str:
    response = client.post(f"{V1}/auth/login", json={"email": email, "password": password})
    return str(response.json()["access_token"])


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_create_and_get_project(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    headers = _auth(_token(client, *admin_credentials))
    created = client.post(
        f"{V1}/projects",
        json={"code": "PRJ-1", "name": "Tower A", "currency": "USD"},
        headers=headers,
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    fetched = client.get(f"{V1}/projects/{project_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["code"] == "PRJ-1"
    assert fetched.json()["status"] == "active"


def test_duplicate_code_conflicts(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    headers = _auth(_token(client, *admin_credentials))
    payload = {"code": "PRJ-DUP", "name": "First", "currency": "USD"}
    assert client.post(f"{V1}/projects", json=payload, headers=headers).status_code == 201
    assert client.post(f"{V1}/projects", json=payload, headers=headers).status_code == 409


def test_list_projects(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    headers = _auth(_token(client, *admin_credentials))
    client.post(
        f"{V1}/projects",
        json={"code": "PRJ-L", "name": "Listed", "currency": "USD"},
        headers=headers,
    )
    listed = client.get(f"{V1}/projects", headers=headers)
    assert listed.status_code == 200
    assert any(p["code"] == "PRJ-L" for p in listed.json())


def test_projects_require_authentication(client: TestClient) -> None:
    assert client.get(f"{V1}/projects").status_code == 401
