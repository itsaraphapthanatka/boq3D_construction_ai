from __future__ import annotations

from fastapi.testclient import TestClient


def test_request_id_is_generated(client: TestClient) -> None:
    response = client.get("/health")
    assert response.headers.get("X-Request-ID")


def test_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "test-correlation-123"})
    assert response.headers.get("X-Request-ID") == "test-correlation-123"


def test_metrics_endpoint_exposes_counters(client: TestClient) -> None:
    client.get("/health")  # generate at least one measured request
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
