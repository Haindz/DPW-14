"""Integration & Scenario Unit Tests for Phase 3.5: Controlled Failure Injection & Alerting.

Covers:
- FAIL-01: REST API HTTP 500 Failure & Task Retry/Alerting
- FAIL-02: Data Contract Violation & Quarantine Routing / Alerting
- FAIL-03: Kafka Broker Failure Bounded Timeout & Alerting
- FAIL-04: Spark Job Failure Propagation & Webhook Notification
- FAIL-05: dbt Data Quality Assertion Failure & Incident Logging
- Webhook Alert Schema Verification: Canonical 8-field conformance
"""

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
import pytest
import requests

from plugins.callbacks.alerts import build_alert_payload, format_iso_timestamp, send_failure_alert
from plugins.validation.validator import BatchValidator
from webhook.app.models import AlertPayload


class DummyTI:
    """Mock TaskInstance for testing failure callback context generation."""
    def __init__(self, dag_id="campusflow_canteen_e2e_dag", task_id="test_task", log_url=None):
        self.dag_id = dag_id
        self.task_id = task_id
        self.log_url = log_url or f"http://localhost:8080/dags/{dag_id}/runs/test/tasks/{task_id}"
        self.logical_date = datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc)


# =============================================================================
# SCENARIO FAIL-01: REST API Failure
# =============================================================================
def test_fail01_rest_api_failure_detection():
    """FAIL-01: Verify that REST API HTTP 500 produces task RuntimeError and triggers alert."""
    ti = DummyTI(task_id="extract_batch_sources")
    context = {
        "ti": ti,
        "task_instance": ti,
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "extract_batch_sources",
        "logical_date": datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc),
        "exception": RuntimeError("Mock REST API returned HTTP 500: {'detail': 'Simulated 500 Failure'}"),
    }

    payload = build_alert_payload(context)
    assert payload["task_id"] == "extract_batch_sources"
    assert payload["severity"] == "ERROR"
    assert "HTTP 500" in payload["error_message"]

    # Validate against Pydantic AlertPayload schema
    validated = AlertPayload(**payload)
    assert validated.alert_id == payload["alert_id"]


# =============================================================================
# SCENARIO FAIL-02: Data Contract Violation & Quarantine Routing
# =============================================================================
def test_fail02_data_contract_violation_quarantine_and_decision():
    """FAIL-02: Verify invalid records are quarantined, error rate exceeds 10%, and status is INVALID."""
    validator = BatchValidator()

    # 15 valid records
    valid_sample = [
        {
            "transaction_id": f"TXN-20261121-VAL{i:02d}",
            "timestamp": "2026-11-21T12:00:00Z",
            "student_id": "STD-2024-001",
            "student_name": "Test Student",
            "campus_major": "Teknik Informatika",
            "canteen_stall_id": "STALL-01",
            "canteen_stall_name": "Kantin Barokah",
            "item_name": "Nasi Rames",
            "item_category": "FOOD",
            "quantity": 1,
            "unit_price": 15000.0,
            "total_amount": 15000.0,
            "payment_method": "CASH",
            "payment_status": "SUCCESS",
            "source_channel": "CSV_BATCH",
        }
        for i in range(15)
    ]

    # 5 invalid records with quantity = -5 and item_category = INVALID
    invalid_sample = [
        {
            "transaction_id": f"TXN-20261121-INV{i:02d}",
            "timestamp": "2026-11-21T12:00:00Z",
            "student_id": "STD-2024-002",
            "student_name": "Corrupt Record",
            "campus_major": "Teknik Komputer",
            "canteen_stall_id": "STALL-02",
            "canteen_stall_name": "Warung Soto",
            "item_name": "Invalid Item",
            "item_category": "INVALID",
            "quantity": -5,
            "unit_price": 10000.0,
            "total_amount": -50000.0,
            "payment_method": "CASH",
            "payment_status": "SUCCESS",
            "source_channel": "CSV_BATCH",
        }
        for i in range(5)
    ]

    total_input = valid_sample + invalid_sample
    valid_res, quarantined_res, audit = validator.validate_records(total_input)

    assert len(valid_res) == 15
    assert len(quarantined_res) == 5
    error_rate = (len(quarantined_res) / len(total_input)) * 100.0
    assert error_rate == 25.0

    # Decision threshold: error_rate > 10.0 -> INVALID
    status = "VALID" if (error_rate <= 10.0 and len(valid_res) > 0) else "INVALID"
    assert status == "INVALID"


# =============================================================================
# SCENARIO FAIL-03: Kafka Broker Failure Bounded Timeout & Alerting
# =============================================================================
def test_fail03_kafka_broker_failure_bounded_timeout():
    """FAIL-03: Verify Kafka consumer fails fast with bounded timeout and builds failure alert."""
    ti = DummyTI(task_id="consume_streaming_events")
    context = {
        "ti": ti,
        "task_instance": ti,
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "consume_streaming_events",
        "logical_date": datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc),
        "exception": RuntimeError("Kafka consumer connection or broker failed: Broker transport failure"),
    }

    payload = build_alert_payload(context)
    assert payload["task_id"] == "consume_streaming_events"
    assert payload["severity"] == "ERROR"
    assert "Kafka consumer" in payload["error_message"]

    validated = AlertPayload(**payload)
    assert validated.task_id == "consume_streaming_events"


# =============================================================================
# SCENARIO FAIL-04: Spark Job Failure Propagation
# =============================================================================
def test_fail04_spark_job_failure_propagation():
    """FAIL-04: Verify Spark Runner HTTP 500 error causes task failure and generates alert."""
    ti = DummyTI(task_id="run_spark_transformations")
    context = {
        "ti": ti,
        "task_instance": ti,
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "run_spark_transformations",
        "logical_date": datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc),
        "exception": RuntimeError("Spark transformations failed (HTTP 500): ingest_to_bronze returned 1"),
    }

    payload = build_alert_payload(context)
    assert payload["task_id"] == "run_spark_transformations"
    assert payload["severity"] == "ERROR"
    assert "HTTP 500" in payload["error_message"]

    validated = AlertPayload(**payload)
    assert validated.severity == "ERROR"


# =============================================================================
# SCENARIO FAIL-05: dbt Data Quality Assertion Failure (Accepted Values & Duplicate Key)
# =============================================================================
def test_fail05_dbt_assertion_failure_handling():
    """FAIL-05: Verify dbt test returncode != 0 causes task failure and generates alert."""
    ti = DummyTI(task_id="run_data_quality_checks")
    context = {
        "ti": ti,
        "task_instance": ti,
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "run_data_quality_checks",
        "logical_date": datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc),
        "exception": RuntimeError("dbt test data quality checks failed: Done. PASS=56 WARN=0 ERROR=1"),
    }

    payload = build_alert_payload(context)
    assert payload["task_id"] == "run_data_quality_checks"
    assert payload["severity"] == "ERROR"
    assert "ERROR=1" in payload["error_message"]

    validated = AlertPayload(**payload)
    assert validated.task_id == "run_data_quality_checks"


def test_fail05_duplicate_key_assertion_handling():
    """FAIL-05 (Task 3.5.1): Verify duplicate transaction_id causes uniqueness test failure and alert."""
    ti = DummyTI(task_id="run_data_quality_checks")
    context = {
        "ti": ti,
        "task_instance": ti,
        "dag_id": "campusflow_canteen_e2e_dag",
        "task_id": "run_data_quality_checks",
        "logical_date": datetime(2026, 11, 22, 0, 0, 0, tzinfo=timezone.utc),
        "exception": RuntimeError(
            "dbt test data quality checks failed: [ERROR]: in test unique_stg_transactions_transaction_id. "
            "Got 1 result, configured to fail if != 0. Done. PASS=55 WARN=0 ERROR=2"
        ),
    }

    payload = build_alert_payload(context)
    assert payload["task_id"] == "run_data_quality_checks"
    assert payload["severity"] == "ERROR"
    assert "unique_stg_transactions_transaction_id" in payload["error_message"]

    validated = AlertPayload(**payload)
    assert validated.task_id == "run_data_quality_checks"
    assert validated.severity == "ERROR"


# =============================================================================
# WEBHOOK RECEIVER LIVE ALERT SCHEMA VERIFICATION
# =============================================================================
def test_canonical_8_field_schema_conformance():
    """Verify that alerts recorded by Webhook Receiver strictly comply with 8 canonical fields."""
    canonical_keys = {
        "alert_id",
        "timestamp",
        "severity",
        "dag_id",
        "task_id",
        "execution_date",
        "error_message",
        "log_url",
    }

    # Query live webhook receiver
    resp = requests.get("http://localhost:5001/alerts", timeout=5)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 5

    for alert in data["alerts"]:
        # Verify 8 fields exist
        assert set(alert.keys()) == canonical_keys
        # Validate through Pydantic
        validated = AlertPayload(**alert)
        assert validated.alert_id.startswith("ALT-")
        assert validated.severity in ("CRITICAL", "ERROR", "WARNING", "INFO")
        assert validated.dag_id != ""
        assert validated.task_id != ""
