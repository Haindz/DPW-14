"""
Test Suite for Kafka Event Producer (CampusFlow Layer 1 - Task 1.4).
Validates canonical transaction serialization, message key partitioning contract,
CLI options, and live broker delivery acknowledgments.
"""
import json
import subprocess
import sys
import pytest

from api.app.generator import generate_single_transaction
from api.app.models import CanteenTransaction, SourceChannelEnum
from kafka.producer import (
    CANONICAL_COLUMNS,
    serialize_canonical_transaction,
    run_producer,
)

BROKER_ADDRESS = "localhost:9092"
TOPIC_NAME = "campusflow.canteen.transactions"


def test_t1_serialization_schema_and_keys():
    """Test 1: Verify message key is student_id bytes and payload has 15 canonical fields."""
    txn = generate_single_transaction(source_channel=SourceChannelEnum.KAFKA_STREAM)
    key_bytes, val_bytes, payload = serialize_canonical_transaction(txn)

    # Key must be student_id encoded in UTF-8
    assert key_bytes == txn.student_id.encode("utf-8")

    # Value must be valid JSON
    decoded = json.loads(val_bytes.decode("utf-8"))
    assert isinstance(decoded, dict)

    # All 15 canonical fields must be present
    for col in CANONICAL_COLUMNS:
        assert col in decoded, f"Missing canonical column '{col}' in producer payload"

    # Source channel must be KAFKA_STREAM
    assert decoded["source_channel"] == "KAFKA_STREAM"

    # Re-validate with CanteenTransaction Pydantic model
    validated = CanteenTransaction.model_validate(decoded)
    assert validated.source_channel == SourceChannelEnum.KAFKA_STREAM
    assert validated.transaction_id == txn.transaction_id


def test_t2_producer_payload_formula_integrity():
    """Test 2: Verify total_amount == quantity * unit_price."""
    for _ in range(20):
        txn = generate_single_transaction(source_channel=SourceChannelEnum.KAFKA_STREAM)
        _, _, payload = serialize_canonical_transaction(txn)
        expected = round(payload["quantity"] * payload["unit_price"], 2)
        assert abs(payload["total_amount"] - expected) < 0.01


def test_t3_producer_cli_help():
    """Test 3: Verify producer CLI arguments support --broker, --topic, --count, --delay."""
    cmd = [sys.executable, "kafka/producer.py", "--help"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0
    assert "--broker" in result.stdout
    assert "--topic" in result.stdout
    assert "--count" in result.stdout
    assert "--delay" in result.stdout


def test_t4_live_producer_stream_delivery():
    """Test 4: Verify end-to-end streaming delivery with broker acknowledgments."""
    # Stream a batch of 10 messages with 0 delay to verify broker delivery callbacks
    success = run_producer(
        broker=BROKER_ADDRESS,
        topic=TOPIC_NAME,
        count=10,
        delay=0.01,
        date_str="2026-11-21",
    )
    assert success is True
