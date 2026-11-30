"""
Test Suite for Batch CSV Generator (CampusFlow Layer 1 - Task 1.2 & Task 1.2.1).
Validates CLI execution, schema compliance, data quality, transaction integrity,
quoting policy (spaces/commas), embedded quote escaping, and LF line terminators.
"""
import csv
import io
import subprocess
import sys
from pathlib import Path
import pytest
from pydantic import ValidationError

from scripts.generate_csv import CANONICAL_COLUMNS, format_csv_value, generate_csv_file
from api.app.models import CanteenTransaction

SEED_CSV_PATH = Path("data/batch/canteen_transactions_seed.csv")


def test_t1_generate_csv_function_and_file_creation(tmp_path):
    """Test 1: generate_csv_file creates the file with exact count."""
    test_out = tmp_path / "test_seed.csv"
    count = generate_csv_file(records=500, date_str="2026-11-21", output_path=str(test_out))
    assert count == 500
    assert test_out.exists()


def test_t2_csv_parsing_and_count():
    """Test 2: Ensure canteen_transactions_seed.csv exists and parses exactly >= 500 records."""
    assert SEED_CSV_PATH.exists(), f"Seed file {SEED_CSV_PATH} does not exist"
    with open(SEED_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        records = list(reader)

    assert len(records) == 500, f"Expected exactly 500 records, got {len(records)}"


def test_t3_schema_and_column_headers():
    """Test 3: Validate all 15 canonical columns exist in exact order without extras or missing."""
    with open(SEED_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)

    assert header == CANONICAL_COLUMNS
    assert len(header) == 15


def test_t4_no_empty_fields_and_source_channel():
    """Test 4: Verify no empty fields and source_channel is strictly CSV_BATCH."""
    with open(SEED_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            for col in CANONICAL_COLUMNS:
                assert row[col] is not None and row[col].strip() != "", (
                    f"Row {idx} has empty value for column '{col}'"
                )
            assert row["source_channel"] == "CSV_BATCH", (
                f"Row {idx} source_channel expected 'CSV_BATCH', got '{row['source_channel']}'"
            )


def test_t5_transaction_integrity_and_uniqueness():
    """Test 5: Ensure transaction_id uniqueness and canonical contract validation for all records."""
    with open(SEED_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        records = list(reader)

    seen_ids = set()
    for row in records:
        txn_id = row["transaction_id"]
        assert txn_id not in seen_ids, f"Duplicate transaction_id: {txn_id}"
        seen_ids.add(txn_id)

        # Validate with CanteenTransaction Pydantic model
        validated = CanteenTransaction.model_validate(row)
        assert validated.source_channel == "CSV_BATCH"

        # Mathematical integrity: total_amount == quantity * unit_price
        expected_total = round(float(row["quantity"]) * float(row["unit_price"]), 2)
        assert abs(float(row["total_amount"]) - expected_total) < 0.01


def test_t6_timestamp_date_matches_parameter():
    """Test 6: Verify all timestamps start with requested date 2026-11-21."""
    with open(SEED_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            assert row["timestamp"].startswith("2026-11-21")


def test_t7_cli_arguments_success(tmp_path):
    """Test 7: CLI executes successfully and creates specified number of records."""
    out_file = tmp_path / "cli_test.csv"
    cmd = [
        sys.executable,
        "scripts/generate_csv.py",
        "--records", "50",
        "--date", "2026-11-22",
        "--output", str(out_file),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0
    assert "[SUCCESS]" in result.stdout
    assert out_file.exists()

    with open(out_file, newline="", encoding="utf-8") as f:
        records = list(csv.DictReader(f))
    assert len(records) == 50
    assert all(r["timestamp"].startswith("2026-11-22") for r in records)


def test_t8_cli_invalid_date_rejected():
    """Test 8: CLI exits with non-zero return code when invalid date format is supplied."""
    cmd = [
        sys.executable,
        "scripts/generate_csv.py",
        "--date", "invalid-date",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode != 0
    assert "Invalid date" in result.stderr or "error" in result.stderr.lower()


def test_t9_cli_invalid_records_rejected():
    """Test 9: CLI exits with non-zero return code when invalid record count is supplied."""
    cmd = [
        sys.executable,
        "scripts/generate_csv.py",
        "--records", "-5",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode != 0
    assert "Invalid records count" in result.stderr or "error" in result.stderr.lower()


# --- TASK 1.2.1 SPECIFIC TESTS ---

def test_t10_quoting_for_fields_with_spaces_in_raw_csv():
    """Test 10 (Task 1.2.1): Text fields with spaces must be enclosed in double quotes in raw CSV."""
    with open(SEED_CSV_PATH, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    # Skip header
    data_lines = lines[1:]
    assert len(data_lines) == 500

    for line in data_lines:
        # Check that double quotes exist in each record line (for student_name, campus_major, stall_name, item_name)
        assert '"' in line, f"Line missing quotes for spaced fields: {line}"
        # Parse with standard reader and check that fields with spaces come from quoted segments
        row = list(csv.reader(io.StringIO(line)))[0]
        # In canonical schema: col 3 (student_name), col 4 (campus_major), col 6 (canteen_stall_name), col 7 (item_name)
        for idx in [3, 4, 6, 7]:
            val = row[idx]
            if " " in val:
                # Raw line must contain '"' + val + '"'
                assert f'"{val}"' in line, f"Expected '\"{val}\"' in raw line: {line}"


def test_t11_quoting_for_fields_with_commas():
    """Test 11 (Task 1.2.1): format_csv_value quotes any value containing a comma."""
    val_with_comma = "Soto, Ayam Spesial"
    formatted = format_csv_value(val_with_comma)
    assert formatted == '"Soto, Ayam Spesial"'

    # Verify standard reader decodes it back accurately
    parsed = list(csv.reader(io.StringIO(formatted)))[0][0]
    assert parsed == val_with_comma


def test_t12_embedded_quotes_handling():
    """Test 12 (Task 1.2.1): Embedded double quotes are escaped as double-double quotes ("")."""
    val_with_quotes = 'Ayam "Geprek" Super'
    formatted = format_csv_value(val_with_quotes)
    assert formatted == '"Ayam ""Geprek"" Super"'

    # Verify standard reader decodes it back accurately
    parsed = list(csv.reader(io.StringIO(formatted)))[0][0]
    assert parsed == val_with_quotes


def test_t13_byte_level_line_terminator_lf_only():
    """Test 13 (Task 1.2.1): Verify byte-level line terminator is strictly LF (\\n), never CRLF (\\r\\n)."""
    with open(SEED_CSV_PATH, "rb") as f:
        raw_bytes = f.read()

    assert b"\r" not in raw_bytes, "Found Carriage Return (\\r / 0x0D) in CSV file! Must be strict LF only."
    assert b"\n" in raw_bytes, "CSV file missing Line Feed (\\n / 0x0A)."
    assert raw_bytes.endswith(b"\n"), "CSV file must end with LF (\\n)."
