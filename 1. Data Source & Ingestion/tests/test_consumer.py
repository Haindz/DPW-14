"""
Test Suite for Bounded Micro-Batch Kafka Consumer (CampusFlow Layer 1 - Task 1.5).
Validates bounded termination (Condition A: MAX_RECORDS, Condition B: IDLE_TIMEOUT),
JSON and Parquet output integrity, schema compliance, and CLI parameters.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
import pandas as pd
import pytest

from api.app.models import CanteenTransaction, SourceChannelEnum
from kafka.consumer import (
    CANONICAL_COLUMNS,
    consume_bounded_batch,
    save_batch_output,
)
from kafka.producer import run_producer

BROKER_ADDRESS = "localhost:9092"
TOPIC_NAME = "campusflow.canteen.transactions"


@pytest.fixture(scope="session", autouse=True)
def ensure_seed_messages():
    """Ensure at least 50 messages exist in the topic for consumer testing."""
    run_producer(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        count=50,
        delay=0.01,
        date_str="2026-11-21",
    )


def test_t1_consumer_cli_help():
    """Test 1: Verify consumer CLI arguments support required options and aliases."""
    cmd = [sys.executable, "kafka/consumer.py", "--help"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0
    assert "--broker" in result.stdout
    assert "--topic" in result.stdout
    assert "--max-records" in result.stdout
    assert "--timeout-seconds" in result.stdout
    assert "--output-format" in result.stdout
    assert "--destination" in result.stdout
    assert "--output" in result.stdout
    assert "--group-id" in result.stdout


def test_t2_condition_a_max_records_exit(tmp_path):
    """Test 2: Verify Consumer terminates on Condition A (MAX_RECORDS) when limit is reached."""
    out_file = tmp_path / "batch_max_records.json"
    unique_group = f"test-group-max-{int(time.time() * 1000)}"

    success, exit_reason, count, duration = consume_bounded_batch(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        group_id=unique_group,
        max_records=20,
        timeout_seconds=15.0,
        destination=str(out_file),
        output_format="json",
        auto_offset_reset="earliest",
    )

    assert success is True
    assert exit_reason == "MAX_RECORDS"
    assert count == 20
    assert out_file.exists()

    with open(out_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 20


def test_t3_condition_b_idle_timeout_exit(tmp_path):
    """Test 3: Verify Consumer terminates on Condition B (IDLE_TIMEOUT) without hanging."""
    out_file = tmp_path / "batch_idle_timeout.json"
    # Use latest offset and unique group so no new messages arrive during test
    unique_group = f"test-group-idle-{int(time.time() * 1000)}"

    start = time.time()
    success, exit_reason, count, duration = consume_bounded_batch(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        group_id=unique_group,
        max_records=100,
        timeout_seconds=3.0,
        destination=str(out_file),
        output_format="json",
        auto_offset_reset="latest",
    )
    elapsed = time.time() - start

    assert success is True
    assert exit_reason == "IDLE_TIMEOUT"
    assert elapsed >= 2.8, f"Expected elapsed >= 2.8s, got {elapsed:.2f}s"
    assert elapsed < 8.0, f"Consumer hung or exceeded timeout: {elapsed:.2f}s"
    assert out_file.exists()


def test_t4_output_json_canonical_integrity(tmp_path):
    """Test 4: Verify consumed JSON batch contains valid canonical records matching schema."""
    out_file = tmp_path / "batch_integrity.json"
    unique_group = f"test-group-integrity-{int(time.time() * 1000)}"

    success, exit_reason, count, duration = consume_bounded_batch(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        group_id=unique_group,
        max_records=15,
        timeout_seconds=10.0,
        destination=str(out_file),
        output_format="json",
        auto_offset_reset="earliest",
    )
    assert success is True
    assert count == 15

    with open(out_file, "r", encoding="utf-8") as f:
        records = json.load(f)

    assert len(records) == 15
    for r in records:
        # Pydantic validation confirms all 15 fields
        validated = CanteenTransaction.model_validate(r)
        assert validated.source_channel == SourceChannelEnum.KAFKA_STREAM

        # Mathematical integrity: total_amount == quantity * unit_price
        expected_total = round(float(r["quantity"]) * float(r["unit_price"]), 2)
        assert abs(float(r["total_amount"]) - expected_total) < 0.01


def test_t5_output_parquet_format(tmp_path):
    """Test 5: Verify Parquet output creation, readability, and column alignment."""
    out_file = tmp_path / "batch_test.parquet"
    unique_group = f"test-group-parquet-{int(time.time() * 1000)}"

    success, exit_reason, count, duration = consume_bounded_batch(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        group_id=unique_group,
        max_records=10,
        timeout_seconds=10.0,
        destination=str(out_file),
        output_format="parquet",
        auto_offset_reset="earliest",
    )

    assert success is True
    assert count == 10
    assert out_file.exists()

    df = pd.read_parquet(out_file, engine="fastparquet")
    assert len(df) == 10
    assert list(df.columns) == CANONICAL_COLUMNS
    assert (df["source_channel"] == "KAFKA_STREAM").all()


def test_t6_invalid_arguments_rejected():
    """Test 6: Verify non-positive max_records or timeout_seconds returns False."""
    success, reason, count, _ = consume_bounded_batch(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        group_id="test-invalid-args",
        max_records=-1,
        destination="tmp.json",
    )
    assert success is False
    assert reason == "INVALID_ARGUMENTS"
