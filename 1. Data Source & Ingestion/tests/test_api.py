"""
Test Suite for Mock REST API (CampusFlow Layer 1 - Task 1.1).
Covers T1 through T13 acceptance criteria deterministically.
"""
import time
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.app.main import app, simulation_state, _TRANSACTIONS_STORE
from api.app.models import CanteenTransaction


@pytest.fixture(autouse=True)
def reset_simulation():
    """Ensure failure simulation is reset before and after every test."""
    simulation_state.set_mode("reset")
    yield
    simulation_state.set_mode("reset")


@pytest.fixture
def client():
    """Provide a TestClient instance for API calls."""
    return TestClient(app)


# --- T1: Health Check ---
def test_t1_health_check(client):
    """T1: GET /health returns HTTP 200 with status UP."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "UP"
    assert "timestamp" in data
    assert data["service"] == "canteen-mock-api"


# --- T2: GET Transactions (JSON wrapper verification) ---
def test_t2_get_transactions_valid_wrapper(client):
    """T2: GET /api/v1/transactions returns HTTP 200 with valid metadata wrapper."""
    response = client.get("/api/v1/transactions")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert "generated_at" in body
    assert "total_records" in body
    assert isinstance(body["data"], list)
    assert body["total_records"] == len(body["data"])
    assert body["total_records"] > 0


# --- T3: GET Transactions with Limit ---
def test_t3_get_transactions_with_limit(client):
    """T3: GET /api/v1/transactions?limit=5 respects requested record limit."""
    limit = 5
    response = client.get(f"/api/v1/transactions?limit={limit}")
    assert response.status_code == 200
    body = response.json()
    assert body["total_records"] == limit
    assert len(body["data"]) == limit


# --- T4: Filter by Date ---
def test_t4_filter_by_date(client):
    """T4: Filter transactions by specific date YYYY-MM-DD."""
    target_date = "2026-11-25"
    # Seed new transactions for this specific date
    gen_resp = client.post(f"/api/v1/transactions/generate?count=10&date={target_date}")
    assert gen_resp.status_code == 200

    response = client.get(f"/api/v1/transactions?date={target_date}")
    assert response.status_code == 200
    body = response.json()
    assert body["total_records"] >= 10
    for record in body["data"]:
        assert record["timestamp"].startswith(target_date)


# --- T5: Filter by stall_id ---
def test_t5_filter_by_stall_id(client):
    """T5: Filter transactions by stall_id."""
    target_stall = "STALL-01"
    response = client.get(f"/api/v1/transactions?stall_id={target_stall}")
    assert response.status_code == 200
    body = response.json()
    assert body["total_records"] > 0
    for record in body["data"]:
        assert record["canteen_stall_id"] == target_stall


# --- T6: Generate Transactions ---
def test_t6_generate_transactions(client):
    """T6: POST /api/v1/transactions/generate successfully creates specified transactions."""
    initial_resp = client.get("/api/v1/transactions")
    initial_count = initial_resp.json()["total_records"]

    gen_count = 15
    gen_resp = client.post(
        "/api/v1/transactions/generate",
        json={"count": gen_count, "date": "2026-11-21"}
    )
    assert gen_resp.status_code == 200
    gen_body = gen_resp.json()
    assert gen_body["status"] == "success"
    assert gen_body["records_generated"] == gen_count
    assert len(gen_body["data"]) == gen_count

    # Verify store size increased
    after_resp = client.get("/api/v1/transactions")
    assert after_resp.json()["total_records"] == initial_count + gen_count


# --- T7: Transaction ID Uniqueness ---
def test_t7_transaction_id_uniqueness(client):
    """T7: Ensure all generated transaction IDs are unique."""
    # Generate 100 more transactions
    client.post("/api/v1/transactions/generate?count=100")
    response = client.get("/api/v1/transactions")
    records = response.json()["data"]

    txn_ids = [r["transaction_id"] for r in records]
    assert len(txn_ids) == len(set(txn_ids)), "Duplicate transaction_id detected!"


# --- T8: Canonical Schema Compliance ---
def test_t8_canonical_schema_compliance(client):
    """T8: Validate all records strictly comply with canonical schema model."""
    response = client.get("/api/v1/transactions?limit=20")
    records = response.json()["data"]
    assert len(records) > 0

    for raw_record in records:
        # Pydantic validation will raise if any field violates contract
        validated = CanteenTransaction.model_validate(raw_record)
        assert validated.source_channel == "REST_API"
        assert validated.quantity >= 1
        assert validated.unit_price >= 1000.0


# --- T9: Total Amount Assertion ---
def test_t9_total_amount_assertion(client):
    """T9: Verify total_amount == quantity * unit_price for all transactions."""
    response = client.get("/api/v1/transactions")
    records = response.json()["data"]

    for r in records:
        expected = round(r["quantity"] * r["unit_price"], 2)
        assert abs(r["total_amount"] - expected) < 0.01, (
            f"Mismatch: total_amount={r['total_amount']} != expected {expected}"
        )


# --- T10: Failure Mode 500 ---
def test_t10_failure_mode_500(client):
    """T10: POST failure mode 500 triggers HTTP 500 on transaction retrieval."""
    mode_resp = client.post("/api/v1/simulate/failure?mode=500")
    assert mode_resp.status_code == 200
    assert mode_resp.json()["mode"] == "500"

    # Transaction endpoint must return 500
    txn_resp = client.get("/api/v1/transactions")
    assert txn_resp.status_code == 500

    # Health check remains accessible
    health_resp = client.get("/health")
    assert health_resp.status_code == 200


# --- T11: Failure Mode Timeout ---
def test_t11_failure_mode_timeout(client):
    """T11: POST failure mode timeout triggers observable, controlled response latency."""
    mode_resp = client.post("/api/v1/simulate/failure?mode=timeout")
    assert mode_resp.status_code == 200
    assert mode_resp.json()["mode"] == "timeout"

    start = time.perf_counter()
    txn_resp = client.get("/api/v1/transactions?limit=1")
    elapsed = time.perf_counter() - start

    assert txn_resp.status_code == 200
    # Expected timeout duration is 2.0s
    assert elapsed >= 1.8, f"Expected elapsed >= 1.8s, got {elapsed:.2f}s"


# --- T12: Failure Mode Invalid Schema ---
def test_t12_failure_mode_invalid_schema(client):
    """T12: POST failure mode invalid_schema returns corrupted payload that fails canonical validation."""
    mode_resp = client.post("/api/v1/simulate/failure?mode=invalid_schema")
    assert mode_resp.status_code == 200
    assert mode_resp.json()["mode"] == "invalid_schema"

    txn_resp = client.get("/api/v1/transactions")
    assert txn_resp.status_code == 200
    body = txn_resp.json()
    assert body.get("simulated_corrupt_payload") is True
    corrupt_records = body["data"]

    # Validating corrupt records against CanteenTransaction MUST raise ValidationError
    for rec in corrupt_records:
        with pytest.raises(ValidationError):
            CanteenTransaction.model_validate(rec)


# --- T13: Failure Reset ---
def test_t13_failure_reset(client):
    """T13: POST failure mode reset restores normal API behavior from failure states."""
    # Activate failure mode 500 first
    client.post("/api/v1/simulate/failure?mode=500")
    assert client.get("/api/v1/transactions").status_code == 500

    # Reset failure simulation
    reset_resp = client.post("/api/v1/simulate/failure?mode=reset")
    assert reset_resp.status_code == 200
    assert reset_resp.json()["mode"] == "reset"

    # API should now return HTTP 200 with valid data
    txn_resp = client.get("/api/v1/transactions")
    assert txn_resp.status_code == 200
    assert txn_resp.json()["status"] == "success"
    assert len(txn_resp.json()["data"]) > 0
