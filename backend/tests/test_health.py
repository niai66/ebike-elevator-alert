from fastapi.testclient import TestClient


def test_health_check_uses_unified_response(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["message"] == "success"
    assert payload["data"]["status"] == "ok"
    assert payload["data"]["version"] == "0.1.0"
    assert payload["data"]["environment"] == "testing"


def test_unknown_route_uses_unified_error_response(client: TestClient) -> None:
    response = client.get("/api/not-found")

    assert response.status_code == 404
    payload = response.json()
    assert payload["code"] == 404
    assert payload["data"] is None

