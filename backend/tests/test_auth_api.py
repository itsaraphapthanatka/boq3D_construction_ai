from __future__ import annotations

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _login(client: TestClient, email: str, password: str):
    return client.post(f"{V1}/auth/login", json={"email": email, "password": password})


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_success(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    response = _login(client, *admin_credentials)
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


def test_login_rejects_wrong_password(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    response = _login(client, admin_credentials[0], "incorrect")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_me_requires_authentication(client: TestClient) -> None:
    assert client.get(f"{V1}/auth/me").status_code == 401


def test_me_returns_principal(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    tokens = _login(client, *admin_credentials).json()
    response = client.get(f"{V1}/auth/me", headers=_auth_header(tokens["access_token"]))
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_refresh_rotates_and_revokes_old_token(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    tokens = _login(client, *admin_credentials).json()
    rotated = client.post(f"{V1}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    assert rotated.json()["access_token"]
    # The original refresh token is single-use and must now be rejected.
    reused = client.post(f"{V1}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401


def test_rbac_admin_creates_user_and_viewer_is_forbidden(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    admin = _login(client, *admin_credentials).json()
    admin_headers = _auth_header(admin["access_token"])

    created = client.post(
        f"{V1}/users",
        json={
            "email": "viewer@example.com",
            "full_name": "Viewer User",
            "password": "viewer-password-1",
            "role": "viewer",
        },
        headers=admin_headers,
    )
    assert created.status_code == 201

    viewer = _login(client, "viewer@example.com", "viewer-password-1").json()
    viewer_headers = _auth_header(viewer["access_token"])

    # Viewer is denied the admin-only listing; admin is allowed.
    assert client.get(f"{V1}/users", headers=viewer_headers).status_code == 403
    assert client.get(f"{V1}/users", headers=admin_headers).status_code == 200


def test_users_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.post(
        f"{V1}/users",
        json={
            "email": "x@example.com",
            "full_name": "X",
            "password": "password-1",
            "role": "viewer",
        },
    )
    assert response.status_code == 401
