from __future__ import annotations

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _auth(client: TestClient, email: str, password: str) -> dict[str, str]:
    token = client.post(f"{V1}/auth/login", json={"email": email, "password": password}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def test_default_uniformat_system_is_seeded(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    headers = _auth(client, *admin_credentials)
    systems = client.get(f"{V1}/classification-systems", headers=headers)
    assert systems.status_code == 200
    uniformat = [s for s in systems.json() if s["name"] == "UniFormat"]
    assert uniformat and uniformat[0]["is_default"] is True

    system_id = uniformat[0]["id"]
    codes = client.get(f"{V1}/classification-systems/{system_id}/codes", headers=headers)
    assert codes.status_code == 200
    code_values = {c["code"] for c in codes.json()}
    assert {"A", "B1010", "B2010", "C1020"} <= code_values


def test_classification_requires_authentication(client: TestClient) -> None:
    assert client.get(f"{V1}/classification-systems").status_code == 401
