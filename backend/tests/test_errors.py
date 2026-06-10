from __future__ import annotations

from fastapi.testclient import TestClient


def test_unknown_route_returns_problem_json(client: TestClient) -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["instance"] == "/does-not-exist"
    assert body["title"] == "HTTP error"
