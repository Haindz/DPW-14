"""
Test Suite for Kafka Broker and Topic Provisioning (CampusFlow Layer 1 - Task 1.3).
Validates Docker Compose configuration, AdminClient connectivity, and topic constraints.
"""
import subprocess
import sys
import pytest
from confluent_kafka.admin import AdminClient

from kafka.init_topics import init_topic

TOPIC_NAME = "campusflow.canteen.transactions"
BROKER_ADDRESS = "localhost:9092"


def test_t1_compose_config_validation():
    """Test 1: Verify docker-compose.layer1.yml is syntactically valid."""
    cmd = ["docker-compose", "-f", "docker-compose.layer1.yml", "config"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"docker-compose config failed: {res.stderr}"
    assert "image: confluentinc/cp-kafka:7.6.1" in res.stdout
    assert "stream-network" in res.stdout
    assert "source-network" in res.stdout
    assert "campusflow_kafka_data" in res.stdout


def test_t2_kafka_cluster_metadata_connectivity():
    """Test 2: Verify external connectivity to Kafka broker from host."""
    admin = AdminClient({"bootstrap.servers": BROKER_ADDRESS, "socket.timeout.ms": 5000})
    metadata = admin.list_topics(timeout=10.0)
    assert metadata is not None
    assert len(metadata.brokers) > 0, "No brokers found in Kafka cluster metadata"


def test_t3_init_topics_success_and_idempotency():
    """Test 3: Verify init_topic creates or verifies topic successfully."""
    # Run 1: ensure topic exists with 3 partitions and 1 replica
    success_1 = init_topic(
        broker=BROKER_ADDRESS,
        topic_name=TOPIC_NAME,
        partitions=3,
        replication_factor=1,
        timeout=15.0,
    )
    assert success_1 is True

    # Run 2: idempotent check should also return True
    success_2 = init_topic(
        broker=BROKER_ADDRESS,
        topic_name=TOPIC_NAME,
        partitions=3,
        replication_factor=1,
        timeout=15.0,
    )
    assert success_2 is True


def test_t4_topic_metadata_and_partition_count():
    """Test 4: Inspect topic partitions and verify exactly 3 partitions and replication factor 1."""
    admin = AdminClient({"bootstrap.servers": BROKER_ADDRESS})
    metadata = admin.list_topics(timeout=10.0)
    topic = metadata.topics.get(TOPIC_NAME)

    assert topic is not None, f"Topic '{TOPIC_NAME}' not found in cluster"
    assert topic.error is None
    assert len(topic.partitions) == 3, f"Expected 3 partitions, got {len(topic.partitions)}"

    for part_id, part_meta in topic.partitions.items():
        assert len(part_meta.replicas) == 1, (
            f"Partition {part_id} expected 1 replica, got {len(part_meta.replicas)}"
        )


def test_t5_init_topic_detects_mismatch():
    """Test 5: Verify that requesting mismatched partition count or replica count fails."""
    # Requesting 5 partitions when topic has 3 should return False
    mismatch_result = init_topic(
        broker=BROKER_ADDRESS,
        topic_name=TOPIC_NAME,
        partitions=5,
        replication_factor=1,
        timeout=10.0,
    )
    assert mismatch_result is False
