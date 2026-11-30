"""Unit and Integration Tests for Phase 3.2: Webhook Receiver Service."""

import pytest
from fastapi.testclient import TestClient
from webhook.app.main import app
from webhook.app.store import store

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_store():
    """Ensure in-memory store is clean before each test if desired."""
    store.clear()
    yield
    store.clear()


def test_health_endpoint():
    """AC-06: GET /health returns HTTP 200 and healthy status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "webhook-receiver"


def test_submit_valid_alert():
    """AC-02 & AC-03: POST /alert accepts and validates canonical payload."""
    payload = {
        "alert_id": "ALT-20261121-001",
        "timestamp": "2026-11-21T13:50:00Z",
        "severity": "CRITICAL",
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "validate_data_contract",
        "execution_date": "2026-11-21T13:00:00Z",
        "error_message": "Data contract validation failed: 15% error rate exceeded threshold (5%)",
        "log_url": "http://localhost:8080/log"
    }
    response = client.post("/alert", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "received"
    assert data["alert_id"] == "ALT-20261121-001"
    assert data["message"] == "Alert recorded successfully"


def test_get_alerts_history():
    """AC-05: GET /alerts returns recorded alerts and total count."""
    payload = {
        "alert_id": "ALT-20261121-002",
        "timestamp": "2026-11-21T14:00:00Z",
        "severity": "ERROR",
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "extract_batch_sources",
        "execution_date": "2026-11-21T14:00:00Z",
        "error_message": "REST API returned HTTP 500 Internal Server Error",
        "log_url": "http://localhost:8080/log?dag_id=campusflow&task_id=extract"
    }
    client.post("/alert", json=payload)

    response = client.get("/alerts")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["alerts"]) == 1
    recorded = data["alerts"][0]
    assert recorded["alert_id"] == "ALT-20261121-002"
    assert recorded["severity"] == "ERROR"
    assert recorded["dag_id"] == "campusflow_canteen_e2e_dag"
    assert recorded["task_id"] == "extract_batch_sources"


def test_submit_invalid_payload_missing_fields():
    """AC-04: Reject payload missing mandatory canonical fields with HTTP 422."""
    incomplete_payload = {
        "alert_id": "ALT-INVALID-001",
        "severity": "CRITICAL"
        # missing timestamp, dag_id, task_id, execution_date, error_message, log_url
    }
    response = client.post("/alert", json=incomplete_payload)
    assert response.status_code == 422
    assert store.total == 0


def test_submit_invalid_payload_empty_strings():
    """AC-04: Reject payload with empty or whitespace-only strings."""
    invalid_payload = {
        "alert_id": "   ",
        "timestamp": "2026-11-21T13:50:00Z",
        "severity": "CRITICAL",
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "validate_data_contract",
        "execution_date": "2026-11-21T13:00:00Z",
        "error_message": "",
        "log_url": "http://localhost:8080/log"
    }
    response = client.post("/alert", json=invalid_payload)
    assert response.status_code == 422
    assert store.total == 0


def test_submit_invalid_log_url():
    """AC-04: Reject payload with invalid URL."""
    invalid_payload = {
        "alert_id": "ALT-URL-001",
        "timestamp": "2026-11-21T13:50:00Z",
        "severity": "CRITICAL",
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "validate_data_contract",
        "execution_date": "2026-11-21T13:00:00Z",
        "error_message": "Valid error message",
        "log_url": "not-a-valid-http-url"
    }
    response = client.post("/alert", json=invalid_payload)
    assert response.status_code == 422
    assert store.total == 0


def test_multiple_alerts_accumulated():
    """AC-05: Ensure multiple alerts accumulate accurately in store."""
    for i in range(3):
        payload = {
            "alert_id": f"ALT-BATCH-{i:03d}",
            "timestamp": f"2026-11-21T1{i}:00:00Z",
            "severity": "WARNING",
            "dag_id": "campusflow_canteen_e2e_dag",
            "task_id": f"task_{i}",
            "execution_date": "2026-11-21T10:00:00Z",
            "error_message": f"Warning message {i}",
            "log_url": f"http://localhost:8080/task_{i}"
        }
        res = client.post("/alert", json=payload)
        assert res.status_code == 201

    get_res = client.get("/alerts")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["total"] == 3
    assert len(data["alerts"]) == 3
