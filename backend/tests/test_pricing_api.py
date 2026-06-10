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
    client: TestClient, headers: dict[str, str], ifc_bytes: bytes, code: str = "PRJ-P"
) -> tuple[str, str, str]:
    project_id = client.post(
        f"{V1}/projects", json={"code": code, "name": "P", "currency": "USD"}, headers=headers
    ).json()["id"]
    model_id = client.post(
        f"{V1}/projects/{project_id}/models",
        files={"file": ("m.ifc", ifc_bytes, "application/octet-stream")},
        headers=headers,
    ).json()["id"]
    systems = client.get(f"{V1}/classification-systems", headers=headers).json()
    system_id = next(s["id"] for s in systems if s["name"] == "UniFormat")
    return project_id, model_id, system_id


def test_rate_card_crud(client: TestClient, admin_credentials: tuple[str, str]) -> None:
    headers = _auth(_token(client, *admin_credentials))

    created = client.post(
        f"{V1}/rate-cards",
        json={"name": "Standard 2026", "currency": "USD", "version": "1.0"},
        headers=headers,
    )
    assert created.status_code == 201
    card_id = created.json()["id"]
    assert created.json()["item_count"] == 0

    assert any(c["id"] == card_id for c in client.get(f"{V1}/rate-cards", headers=headers).json())

    added = client.post(
        f"{V1}/rate-cards/{card_id}/items",
        json={
            "items": [
                {"classification_code": "B2010", "unit": "m3", "rate": 120.5},
                {"classification_code": "B1010", "unit": None, "rate": 80.0},
            ]
        },
        headers=headers,
    )
    assert added.status_code == 200
    assert len(added.json()) == 2

    detail = client.get(f"{V1}/rate-cards/{card_id}", headers=headers).json()
    assert detail["item_count"] == 2
    assert len(detail["items"]) == 2
    b2010 = next(i for i in detail["items"] if i["classification_code"] == "B2010")

    updated = client.patch(
        f"{V1}/rate-cards/{card_id}/items/{b2010['id']}", json={"rate": 200.0}, headers=headers
    )
    assert updated.status_code == 200
    assert updated.json()["rate"] == 200.0

    assert (
        client.delete(
            f"{V1}/rate-cards/{card_id}/items/{b2010['id']}", headers=headers
        ).status_code
        == 204
    )
    assert client.get(f"{V1}/rate-cards/{card_id}", headers=headers).json()["item_count"] == 1


def test_rate_card_rbac_and_not_found(
    client: TestClient, admin_credentials: tuple[str, str]
) -> None:
    admin_headers = _auth(_token(client, *admin_credentials))
    client.post(
        f"{V1}/users",
        json={
            "email": "viewer-rc@example.com",
            "full_name": "V",
            "password": "viewer-password-1",
            "role": "viewer",
        },
        headers=admin_headers,
    )
    viewer_headers = _auth(_token(client, "viewer-rc@example.com", "viewer-password-1"))
    denied = client.post(
        f"{V1}/rate-cards",
        json={"name": "X", "currency": "USD", "version": "1"},
        headers=viewer_headers,
    )
    assert denied.status_code == 403

    missing = client.get(
        f"{V1}/rate-cards/{'0' * 8}-0000-0000-0000-000000000000", headers=admin_headers
    )
    assert missing.status_code == 404


def test_boq_pricing_endpoints(
    client: TestClient, admin_credentials: tuple[str, str], sample_ifc_bytes: bytes
) -> None:
    headers = _auth(_token(client, *admin_credentials))
    project_id, model_id, system_id = _setup_project_model_system(client, headers, sample_ifc_bytes)
    # The model isn't parsed in API tests (no worker), so the BOQ is empty — this exercises the
    # pricing endpoint plumbing; rich apply math is covered in the service test.
    boq_id = client.post(
        f"{V1}/projects/{project_id}/boqs",
        json={"model_version_id": model_id, "classification_system_id": system_id, "name": "BOQ"},
        headers=headers,
    ).json()["id"]

    # Markup is reflected on the BOQ + its totals.
    marked = client.patch(
        f"{V1}/boqs/{boq_id}/markup",
        json={"overhead_pct": 10.0, "profit_pct": 8.0, "contingency_pct": 5.0},
        headers=headers,
    )
    assert marked.status_code == 200
    assert marked.json()["overhead_pct"] == 10.0
    assert marked.json()["totals"]["grand_total"] == 0.0  # no priced items yet

    # GET returns totals.
    detail = client.get(f"{V1}/boqs/{boq_id}", headers=headers)
    assert detail.status_code == 200
    assert "totals" in detail.json()

    usd_card = client.post(
        f"{V1}/rate-cards", json={"name": "USD", "currency": "USD", "version": "1"}, headers=headers
    ).json()["id"]
    applied = client.post(
        f"{V1}/boqs/{boq_id}/apply-rate-card", json={"rate_card_id": usd_card}, headers=headers
    )
    assert applied.status_code == 200
    assert applied.json()["matched_items"] == 0  # empty BOQ

    # A rate card in a different currency is rejected.
    eur_card = client.post(
        f"{V1}/rate-cards", json={"name": "EUR", "currency": "EUR", "version": "1"}, headers=headers
    ).json()["id"]
    mismatch = client.post(
        f"{V1}/boqs/{boq_id}/apply-rate-card", json={"rate_card_id": eur_card}, headers=headers
    )
    assert mismatch.status_code == 422

    # After finalize, pricing mutations are locked.
    assert client.post(f"{V1}/boqs/{boq_id}/finalize", headers=headers).status_code == 200
    locked = client.patch(
        f"{V1}/boqs/{boq_id}/markup",
        json={"overhead_pct": 1.0, "profit_pct": 1.0, "contingency_pct": 1.0},
        headers=headers,
    )
    assert locked.status_code == 409
