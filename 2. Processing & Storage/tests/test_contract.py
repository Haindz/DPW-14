"""
Unit Tests for CampusFlow Data Contract & Dead-Letter Quarantine Engine
Covers all 30 test cases specified in Task2.1.md Section 11.
"""

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid
import pytest
from pydantic import ValidationError

from validation.contract import (
    CampusMajorEnum,
    ItemCategoryEnum,
    PaymentMethodEnum,
    PaymentStatusEnum,
    SourceChannelEnum,
    CanteenTransactionContract,
)
from validation.validator import BatchValidator


@pytest.fixture
def valid_transaction_payload():
    """Returns a canonical valid canteen transaction dictionary."""
    return {
        "transaction_id": "TXN-20261121-00101",
        "timestamp": "2026-11-21T05:30:12Z",
        "student_id": "STD-2024-001",
        "student_name": "Rizky Pratama",
        "campus_major": "Sains Data Terapan",
        "canteen_stall_id": "STALL-01",
        "canteen_stall_name": "Warung Soto Lamongan",
        "item_name": "Soto Ayam Komplit",
        "item_category": "FOOD",
        "quantity": 2,
        "unit_price": 18000.0,
        "total_amount": 36000.0,
        "payment_method": "QRIS",
        "payment_status": "SUCCESS",
        "source_channel": "REST_API",
    }


# =====================================================================
# CONTRACT TESTS (1 - 18)
# =====================================================================

def test_01_canonical_valid_transaction(valid_transaction_payload):
    """Test 1: Canonical valid transaction -> Accepted"""
    model = CanteenTransactionContract(**valid_transaction_payload)
    assert model.transaction_id == "TXN-20261121-00101"
    assert model.student_id == "STD-2024-001"
    assert model.total_amount == 36000.0
    assert model.quantity == 2


def test_02_campusflow_transaction_id(valid_transaction_payload):
    """Test 2: CampusFlow transaction ID -> Accepted"""
    payload = deepcopy(valid_transaction_payload)
    payload["transaction_id"] = "TXN-20261121-A1B2C"
    model = CanteenTransactionContract(**payload)
    assert model.transaction_id == "TXN-20261121-A1B2C"


def test_03_uuid_v4_transaction_id(valid_transaction_payload):
    """Test 3: UUID v4 transaction ID -> Accepted"""
    payload = deepcopy(valid_transaction_payload)
    random_uuid_v4 = str(uuid.uuid4())
    payload["transaction_id"] = random_uuid_v4
    model = CanteenTransactionContract(**payload)
    assert model.transaction_id == random_uuid_v4


def test_04_invalid_transaction_id(valid_transaction_payload):
    """Test 4: Invalid transaction ID -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["transaction_id"] = "TXN-INVALID-99"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)

    # UUID v1 is not accepted
    payload["transaction_id"] = str(uuid.uuid1())
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_05_invalid_student_id(valid_transaction_payload):
    """Test 5: Invalid student ID -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["student_id"] = "STD-2024-42"  # only 2 digits at end
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)

    payload["student_id"] = "MAHASISWA-001"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_06_invalid_campus_major(valid_transaction_payload):
    """Test 6: Invalid campus major -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["campus_major"] = "Sistem Informasi"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_07_invalid_item_category(valid_transaction_payload):
    """Test 7: Invalid item category -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["item_category"] = "DESSERT"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_08_invalid_payment_method(valid_transaction_payload):
    """Test 8: Invalid payment method -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["payment_method"] = "PAYPAL"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_09_invalid_payment_status(valid_transaction_payload):
    """Test 9: Invalid payment status -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["payment_status"] = "CANCELLED"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_10_invalid_source_channel(valid_transaction_payload):
    """Test 10: Invalid source channel -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["source_channel"] = "GRAPHQL"
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_11_quantity_zero(valid_transaction_payload):
    """Test 11: Quantity = 0 -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["quantity"] = 0
    payload["total_amount"] = 0.0
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_12_quantity_greater_than_fifty(valid_transaction_payload):
    """Test 12: Quantity > 50 -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["quantity"] = 51
    payload["total_amount"] = 51 * payload["unit_price"]
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_13_unit_price_below_minimum(valid_transaction_payload):
    """Test 13: Unit price below minimum (< 1000) -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["quantity"] = 1
    payload["unit_price"] = 999.0
    payload["total_amount"] = 999.0
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_14_unit_price_above_maximum(valid_transaction_payload):
    """Test 14: Unit price above maximum (> 200000) -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["quantity"] = 1
    payload["unit_price"] = 200001.0
    payload["total_amount"] = 200001.0
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_15_incorrect_total_amount(valid_transaction_payload):
    """Test 15: Incorrect total amount (doesn't match quantity * unit_price) -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["quantity"] = 2
    payload["unit_price"] = 15000.0
    payload["total_amount"] = 25000.0  # Should be 30000.0
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_16_timestamp_without_utc_z(valid_transaction_payload):
    """Test 16: Timestamp without UTC Z -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["timestamp"] = "2026-11-21T05:30:12"  # Missing Z
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)

    payload["timestamp"] = "2026-11-21 05:30:12"  # Space instead of T and missing Z
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)

    payload["timestamp"] = "2026-11-21T05:30:12+07:00"  # Non-canonical offset
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_17_missing_required_field(valid_transaction_payload):
    """Test 17: Missing required field -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    del payload["student_name"]
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


def test_18_null_required_field(valid_transaction_payload):
    """Test 18: Null required field -> Rejected"""
    payload = deepcopy(valid_transaction_payload)
    payload["student_name"] = None
    with pytest.raises(ValidationError):
        CanteenTransactionContract(**payload)


# =====================================================================
# BATCH VALIDATOR TESTS (19 - 30)
# =====================================================================

def test_19_csv_valid_records(tmp_path, valid_transaction_payload):
    """Test 19: CSV valid records -> Accepted"""
    csv_file = tmp_path / "test.csv"
    headers = list(valid_transaction_payload.keys())
    with open(csv_file, "w", encoding="utf-8") as f:
        f.write(",".join(headers) + "\n")
        f.write(",".join(str(valid_transaction_payload[k]) for k in headers) + "\n")

    validator = BatchValidator(batch_id="TEST-CSV-01")
    records = validator.load_records(csv_file)
    valid, quarantine, report = validator.validate_records(records)

    assert len(valid) == 1
    assert len(quarantine) == 0
    assert report["valid_records"] == 1
    assert report["status"] == "PASSED"


def test_20_json_array(tmp_path, valid_transaction_payload):
    """Test 20: JSON array -> Accepted"""
    json_file = tmp_path / "test_array.json"
    data = [valid_transaction_payload, deepcopy(valid_transaction_payload)]
    data[1]["transaction_id"] = "TXN-20261121-00102"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(data, f)

    validator = BatchValidator(batch_id="TEST-JSON-ARR-01")
    records = validator.load_records(json_file)
    valid, quarantine, report = validator.validate_records(records)

    assert len(valid) == 2
    assert len(quarantine) == 0
    assert report["total_records"] == 2


def test_21_single_json_object(tmp_path, valid_transaction_payload):
    """Test 21: Single JSON object -> Accepted"""
    json_file = tmp_path / "test_single.json"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(valid_transaction_payload, f)

    validator = BatchValidator(batch_id="TEST-SINGLE-JSON-01")
    records = validator.load_records(json_file)
    valid, quarantine, report = validator.validate_records(records)

    assert len(valid) == 1
    assert len(quarantine) == 0
    assert report["total_records"] == 1


def test_22_rest_api_wrapper(tmp_path, valid_transaction_payload):
    """Test 22: REST API wrapper -> Accepted"""
    json_file = tmp_path / "test_wrapper.json"
    wrapper = {
        "status": "success",
        "generated_at": "2026-11-21T13:45:00Z",
        "total_records": 1,
        "data": [valid_transaction_payload],
    }
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(wrapper, f)

    validator = BatchValidator(batch_id="TEST-REST-WRAPPER-01")
    records = validator.load_records(json_file)
    valid, quarantine, report = validator.validate_records(records)

    assert len(valid) == 1
    assert len(quarantine) == 0
    assert report["valid_records"] == 1


def test_23_mixed_valid_invalid_batch(valid_transaction_payload):
    """Test 23: Mixed valid-invalid batch -> Correctly separated"""
    batch = [
        deepcopy(valid_transaction_payload),
        deepcopy(valid_transaction_payload),
        deepcopy(valid_transaction_payload),
        deepcopy(valid_transaction_payload),
        deepcopy(valid_transaction_payload),
    ]
    batch[0]["transaction_id"] = "TXN-20261121-00001"
    batch[1]["transaction_id"] = "TXN-20261121-00002"
    batch[2]["transaction_id"] = "TXN-20261121-00003"
    # Make record 3 invalid (bad major)
    batch[3]["campus_major"] = "Manajemen Akuntansi"
    # Make record 4 invalid (bad calculation)
    batch[4]["total_amount"] = 999999.0

    validator = BatchValidator(batch_id="TEST-MIXED-01")
    valid, quarantine, report = validator.validate_records(batch)

    assert len(valid) == 3
    assert len(quarantine) == 2
    assert report["total_records"] == 5
    assert report["valid_records"] == 3
    assert report["quarantined_records"] == 2
    assert report["error_rate_percent"] == 40.0


def test_24_invalid_record_in_middle_of_batch(valid_transaction_payload):
    """Test 24: Invalid record in middle of batch -> Processing continues"""
    rec1 = deepcopy(valid_transaction_payload)
    rec1["transaction_id"] = "TXN-20261121-00001"

    rec2 = deepcopy(valid_transaction_payload)
    rec2["transaction_id"] = "INVALID_ID"

    rec3 = deepcopy(valid_transaction_payload)
    rec3["transaction_id"] = "TXN-20261121-00003"

    batch = [rec1, rec2, rec3]
    validator = BatchValidator(batch_id="TEST-MIDDLE-INVALID-01")
    valid, quarantine, report = validator.validate_records(batch)

    assert len(valid) == 2
    assert len(quarantine) == 1
    # Check that record 3 was processed and is in valid records
    assert valid[0]["transaction_id"] == "TXN-20261121-00001"
    assert valid[1]["transaction_id"] == "TXN-20261121-00003"
    assert quarantine[0]["source_record"] == 2


def test_25_quarantine_contains_error_reasons(valid_transaction_payload):
    """Test 25: Quarantine contains error_reasons -> Verified"""
    bad_record = deepcopy(valid_transaction_payload)
    bad_record["student_id"] = "INVALID-STUDENT"

    validator = BatchValidator()
    _, quarantine_rec = validator.validate_record(bad_record, index=5)

    assert quarantine_rec is not None
    assert "error_reasons" in quarantine_rec
    assert isinstance(quarantine_rec["error_reasons"], list)
    assert len(quarantine_rec["error_reasons"]) >= 1

    err = quarantine_rec["error_reasons"][0]
    assert "field" in err
    assert "message" in err
    assert "type" in err
    assert err["field"] == "student_id"


def test_26_quarantine_contains_rejected_at(valid_transaction_payload):
    """Test 26: Quarantine contains rejected_at -> Verified"""
    bad_record = deepcopy(valid_transaction_payload)
    bad_record["quantity"] = 0
    bad_record["total_amount"] = 0.0

    validator = BatchValidator()
    _, quarantine_rec = validator.validate_record(bad_record, index=1)

    assert quarantine_rec is not None
    assert "rejected_at" in quarantine_rec
    # Verify ISO-8601 UTC with 'Z'
    rejected_at = quarantine_rec["rejected_at"]
    assert rejected_at.endswith("Z")
    dt = datetime.fromisoformat(rejected_at.replace("Z", "+00:00"))
    assert dt.tzinfo is not None


def test_27_audit_report_counts(valid_transaction_payload):
    """Test 27: Audit report counts -> Correct"""
    batch = [deepcopy(valid_transaction_payload) for _ in range(10)]
    # Invalidate 2 records
    batch[3]["student_id"] = "BAD-ID"
    batch[7]["payment_status"] = "INVALID"

    validator = BatchValidator(batch_id="TEST-AUDIT-COUNTS")
    valid, quarantine, report = validator.validate_records(batch)

    assert report["total_records"] == 10
    assert report["valid_records"] == 8
    assert report["quarantined_records"] == 2
    assert report["total_records"] == report["valid_records"] + report["quarantined_records"]
    assert report["error_rate_percent"] == 20.0
    assert report["status"] == "PASSED"


def test_28_output_json_can_be_reloaded(tmp_path, valid_transaction_payload):
    """Test 28: Output JSON can be reloaded -> Verified"""
    out_valid = tmp_path / "valid.json"
    out_quarantine = tmp_path / "quarantine.json"
    out_report = tmp_path / "report.json"
    in_file = tmp_path / "input.json"

    with open(in_file, "w", encoding="utf-8") as f:
        json.dump([valid_transaction_payload], f)

    validator = BatchValidator(batch_id="TEST-RELOAD")
    validator.process_file(in_file, out_valid, out_quarantine, out_report)

    # Reload valid.json
    with open(out_valid, "r", encoding="utf-8") as f:
        reloaded = json.load(f)

    assert isinstance(reloaded, list)
    assert len(reloaded) == 1
    # Check that reloaded item can be successfully validated by CanteenTransactionContract
    model = CanteenTransactionContract(**reloaded[0])
    assert model.transaction_id == valid_transaction_payload["transaction_id"]


def test_29_structurally_invalid_input(tmp_path):
    """Test 29: Structurally invalid input -> Fatal error handled"""
    bad_json_file = tmp_path / "corrupt.json"
    with open(bad_json_file, "w", encoding="utf-8") as f:
        f.write("{this is not valid json")

    validator = BatchValidator()
    with pytest.raises(ValueError) as excinfo:
        validator.load_records(bad_json_file)

    assert "Failed to parse JSON input" in str(excinfo.value)


def test_30_empty_input_batch(tmp_path):
    """Test 30: Empty input batch -> No division-by-zero error"""
    empty_csv = tmp_path / "empty.csv"
    with open(empty_csv, "w", encoding="utf-8") as f:
        f.write("transaction_id,timestamp,student_id,student_name,campus_major,canteen_stall_id,canteen_stall_name,item_name,item_category,quantity,unit_price,total_amount,payment_method,payment_status,source_channel\n")

    validator = BatchValidator(batch_id="TEST-EMPTY-01")
    records = validator.load_records(empty_csv)
    valid, quarantine, report = validator.validate_records(records)

    assert report["total_records"] == 0
    assert report["valid_records"] == 0
    assert report["quarantined_records"] == 0
    assert report["error_rate_percent"] == 0.0
    assert report["status"] == "PASSED"
