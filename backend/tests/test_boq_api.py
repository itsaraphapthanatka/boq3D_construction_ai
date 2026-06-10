from __future__ import annotations

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _token(client: TestClient, email: str, password: str) -> str:
    return str(
        client.post(f"{V1}/auth/login", json={"email": email, "password": password}).json()[
            "access_token"
        ]
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_project_model_system(
    client: TestClient, headers: dict[str, str], ifc_bytes: bytes, code: str = "PRJ-B"
) -> tuple[str, str, str]:
    project_id = client.post(
        f"{V1}/projects", json={"code": code, "name": "B", "currency": "USD"}, headers=headers
    ).json()["id"]
    model_id = client.post(
        f"{V1}/projects/{project_id}/models",
        files={"file": ("m.ifc", ifc_bytes, "application/octet-stream")},
        headers=headers,
    ).json()["id"]
    systems = client.get(f"{V1}/classification-systems", headers=headers).json()
    system_id = next(s["id"] for s in systems if s["name"] == "UniFormat")
    return project_id, model_id, system_id


def test_generate_and_finalize_boq(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id, model_id, system_id = _setup_project_model_system(client, headers, sample_ifc_bytes)

    # In the API test the model is not parsed (no Redis/worker), so the BOQ is empty —
    # this exercises the endpoint plumbing; rich generation is covered in the service test.
    generated = client.post(
        f"{V1}/projects/{project_id}/boqs",
        json={"model_version_id": model_id, "classification_system_id": system_id, "name": "BOQ-1"},
        headers=headers,
    )
    assert generated.status_code == 201
    boq_id = generated.json()["id"]
    assert generated.json()["status"] == "draft"

    items = client.get(f"{V1}/boqs/{boq_id}/items", headers=headers)
    assert items.status_code == 200
    assert items.json()["total"] == 0

    finalized = client.post(f"{V1}/boqs/{boq_id}/finalize", headers=headers)
    assert finalized.status_code == 200
    assert finalized.json()["status"] == "final"


def test_generate_requires_commercial_role(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    admin_headers = _auth(_token(client, *admin_credentials))
    project_id, model_id, system_id = _setup_project_model_system(
        client, admin_headers, sample_ifc_bytes, code="PRJ-RBAC"
    )
    client.post(
        f"{V1}/users",
        json={
            "email": "viewer2@example.com",
            "full_name": "V",
            "password": "viewer-password-1",
            "role": "viewer",
        },
        headers=admin_headers,
    )
    viewer_headers = _auth(_token(client, "viewer2@example.com", "viewer-password-1"))
    denied = client.post(
        f"{V1}/projects/{project_id}/boqs",
        json={"model_version_id": model_id, "classification_system_id": system_id, "name": "X"},
        headers=viewer_headers,
    )
    assert denied.status_code == 403


def test_boq_requires_authentication(client: TestClient) -> None:
    assert client.get(f"{V1}/boqs/{'0' * 8}-0000-0000-0000-000000000000").status_code == 401


def test_delete_boq(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id, model_id, system_id = _setup_project_model_system(
        client, headers, sample_ifc_bytes, code="PRJ-DEL"
    )
    boq_id = client.post(
        f"{V1}/projects/{project_id}/boqs",
        json={"model_version_id": model_id, "classification_system_id": system_id, "name": "del"},
        headers=headers,
    ).json()["id"]

    # A viewer cannot delete.
    client.post(
        f"{V1}/users",
        json={
            "email": "viewer-del@example.com",
            "full_name": "V",
            "password": "viewer-password-1",
            "role": "viewer",
        },
        headers=headers,
    )
    viewer = _auth(_token(client, "viewer-del@example.com", "viewer-password-1"))
    assert client.delete(f"{V1}/boqs/{boq_id}", headers=viewer).status_code == 403

    # Admin deletes; then it is gone, and deleting again is 404.
    assert client.delete(f"{V1}/boqs/{boq_id}", headers=headers).status_code == 204
    assert client.get(f"{V1}/boqs/{boq_id}", headers=headers).status_code == 404
    assert client.delete(f"{V1}/boqs/{boq_id}", headers=headers).status_code == 404
