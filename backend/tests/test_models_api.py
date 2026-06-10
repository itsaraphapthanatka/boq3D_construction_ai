from __future__ import annotations

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _token(client: TestClient, email: str, password: str) -> str:
    response = client.post(f"{V1}/auth/login", json={"email": email, "password": password})
    return str(response.json()["access_token"])


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_project(client: TestClient, headers: dict[str, str], code: str = "PRJ-M") -> str:
    response = client.post(
        f"{V1}/projects", json={"code": code, "name": "M", "currency": "USD"}, headers=headers
    )
    return str(response.json()["id"])


def test_upload_ifc_model(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id = _create_project(client, headers)

    uploaded = client.post(
        f"{V1}/projects/{project_id}/models",
        files={"file": ("tower.ifc", sample_ifc_bytes, "application/octet-stream")},
        headers=headers,
    )
    assert uploaded.status_code == 202
    body = uploaded.json()
    assert body["status"] == "uploaded"
    assert body["version_no"] == 1
    model_id = body["id"]

    fetched = client.get(f"{V1}/models/{model_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["original_filename"] == "tower.ifc"


def test_upload_rejects_non_ifc_content(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id = _create_project(client, headers, code="PRJ-BAD")
    response = client.post(
        f"{V1}/projects/{project_id}/models",
        files={"file": ("not.ifc", b"this is not an ifc file", "application/octet-stream")},
        headers=headers,
    )
    assert response.status_code == 422


def test_upload_requires_authentication(
    client: TestClient, sample_ifc_bytes: bytes
) -> None:
    response = client.post(
        f"{V1}/projects/{'0' * 8}-0000-0000-0000-000000000000/models",
        files={"file": ("m.ifc", sample_ifc_bytes, "application/octet-stream")},
    )
    assert response.status_code == 401


def test_download_model_file(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id = _create_project(client, headers, code="PRJ-FILE")
    model_id = client.post(
        f"{V1}/projects/{project_id}/models",
        files={"file": ("m.ifc", sample_ifc_bytes, "application/octet-stream")},
        headers=headers,
    ).json()["id"]

    # The raw IFC bytes round-trip (the in-browser viewer fetches these).
    fetched = client.get(f"{V1}/models/{model_id}/file", headers=headers)
    assert fetched.status_code == 200
    assert fetched.content == sample_ifc_bytes

    missing = client.get(
        f"{V1}/models/{'0' * 8}-0000-0000-0000-000000000000/file", headers=headers
    )
    assert missing.status_code == 404
