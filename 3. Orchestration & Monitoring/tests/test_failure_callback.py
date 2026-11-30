"""Unit tests for Phase 3.3: Airflow Failure Callback Integration."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
import pytest
import requests

from plugins.callbacks.alerts import (
    DEFAULT_WEBHOOK_URL,
    build_alert_payload,
    format_iso_timestamp,
    send_failure_alert,
)
from webhook.app.models import AlertPayload


class DummyTaskInstance:
    """Mock Airflow TaskInstance for testing callback context."""
    def __init__(self, dag_id="test_dag", task_id="test_task", log_url="http://localhost:8080/log"):
        self.dag_id = dag_id
        self.task_id = task_id
        self.log_url = log_url
        self.logical_date = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def mock_airflow_context():
    """Create a simulated Airflow 3 callback context."""
    ti = DummyTaskInstance()
    return {
        "task_instance": ti,
        "ti": ti,
        "dag_id": "test_dag",
        "task_id": "test_task",
        "logical_date": datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc),
        "execution_date": datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc),
        "exception": ValueError("Simulated pipeline validation failure: missing mandatory column"),
        "log_url": "http://localhost:8080/log",
    }


def test_payload_construction(mock_airflow_context):
    """Test A: Verify canonical 8 fields and accurate context extraction."""
    payload = build_alert_payload(mock_airflow_context)

    # Verify 8 canonical fields exist
    expected_fields = {
        "alert_id",
        "timestamp",
        "severity",
        "dag_id",
        "task_id",
        "execution_date",
        "error_message",
        "log_url",
    }
    assert set(payload.keys()) == expected_fields

    # Verify field values
    assert payload["alert_id"].startswith("ALT-")
    assert payload["severity"] == "ERROR"
    assert payload["dag_id"] == "test_dag"
    assert payload["task_id"] == "test_task"
    assert "2026-11-22" in payload["execution_date"]
    assert "Simulated pipeline validation failure" in payload["error_message"]
    assert payload["log_url"] == "http://localhost:8080/log"

    # Verify timestamp is ISO-8601
    dt = datetime.fromisoformat(payload["timestamp"])
    assert dt is not None


def test_successful_http_delivery(mock_airflow_context):
    """Test B: Verify correct URL, payload, headers, timeout, and response handling."""
    mock_response = MagicMock()
    mock_response.status_code = 201
    mock_response.text = '{"status": "received", "alert_id": "ALT-1234"}'

    with patch("requests.post", return_value=mock_response) as mock_post:
        send_failure_alert(mock_airflow_context)

        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == DEFAULT_WEBHOOK_URL
        assert kwargs["timeout"] == 5
        assert kwargs["headers"]["Content-Type"] == "application/json"

        delivered_payload = kwargs["json"]
        assert delivered_payload["dag_id"] == "test_dag"
        assert delivered_payload["task_id"] == "test_task"
        assert delivered_payload["severity"] == "ERROR"


def test_http_failure_handled_safely(mock_airflow_context):
    """Test C: Verify HTTP 500 error from server is caught and does not raise."""
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"

    with patch("requests.post", return_value=mock_response):
        # Must execute without raising exception
        try:
            send_failure_alert(mock_airflow_context)
        except Exception as e:
            pytest.fail(f"send_failure_alert raised an exception on HTTP 500: {e}")


def test_network_connection_failure_handled_safely(mock_airflow_context):
    """Test D: Verify timeout and connection errors are caught without raising."""
    # Test connection timeout
    with patch("requests.post", side_effect=requests.exceptions.Timeout("Connection timed out")):
        try:
            send_failure_alert(mock_airflow_context)
        except Exception as e:
            pytest.fail(f"send_failure_alert raised an exception on timeout: {e}")

    # Test connection refused
    with patch("requests.post", side_effect=requests.exceptions.ConnectionError("Connection refused")):
        try:
            send_failure_alert(mock_airflow_context)
        except Exception as e:
            pytest.fail(f"send_failure_alert raised an exception on connection error: {e}")


def test_canonical_schema_compatibility(mock_airflow_context):
    """Test E: Validate generated payload using Pydantic AlertPayload model from Task 3.2."""
    payload = build_alert_payload(mock_airflow_context)

    # Validating using Pydantic v2 AlertPayload
    validated = AlertPayload(**payload)
    assert validated.alert_id == payload["alert_id"]
    assert validated.severity == "ERROR"
    assert validated.dag_id == "test_dag"
    assert validated.task_id == "test_task"
    assert validated.error_message == payload["error_message"]
    assert str(validated.log_url) == "http://localhost:8080/log"


def test_fallback_when_context_missing_optional_keys():
    """Verify fallback defaults when context has minimal fields."""
    sparse_context = {
        "dag_id": "sparse_dag",
        "task_id": "sparse_task",
        "exception": RuntimeError("Runtime crash"),
    }
    payload = build_alert_payload(sparse_context)
    validated = AlertPayload(**payload)
    assert validated.dag_id == "sparse_dag"
    assert validated.task_id == "sparse_task"
    assert "Runtime crash" in validated.error_message
    assert "http://" in str(validated.log_url)
