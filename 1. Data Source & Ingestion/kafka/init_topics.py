#!/usr/bin/env python3
"""
CampusFlow Kafka Topic Provisioning Script.
Idempotently provisions topics on Kafka KRaft broker according to architecture contract.
Strictly verifies partition counts and replication factors.
"""
import argparse
import os
import sys
import time
from typing import Dict, Optional

try:
    from confluent_kafka.admin import AdminClient, NewTopic
    from confluent_kafka import KafkaException
except ImportError:
    print(
        "[ERROR] 'confluent-kafka' is not installed. Please run: pip install confluent-kafka>=2.4.0",
        file=sys.stderr,
    )
    sys.exit(1)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Provision and verify Kafka topics for CampusFlow platform.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--broker",
        type=str,
        default=os.getenv("KAFKA_BROKER_EXTERNAL", "localhost:9092"),
        help="Bootstrap server address (e.g. localhost:9092 or kafka:29092)",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=os.getenv("KAFKA_TOPIC_TRANSACTIONS", "campusflow.canteen.transactions"),
        help="Target topic name to initialize",
    )
    parser.add_argument(
        "--partitions",
        type=int,
        default=3,
        help="Number of partitions for the topic",
    )
    parser.add_argument(
        "--replication-factor",
        type=int,
        default=1,
        help="Replication factor for the topic",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Timeout in seconds for Kafka Admin operations",
    )
    return parser.parse_args()


def init_topic(
    broker: str,
    topic_name: str,
    partitions: int = 3,
    replication_factor: int = 1,
    timeout: float = 30.0,
) -> bool:
    """
    Ensure the target topic exists with the specified partition and replication configuration.
    Returns True if topic was created or already exists with matching configuration.
    Returns False if there is a mismatch or operation failure.
    """
    conf = {
        "bootstrap.servers": broker,
        "socket.timeout.ms": int(timeout * 1000),
    }

    try:
        admin_client = AdminClient(conf)
    except Exception as e:
        print(f"[ERROR] Failed to initialize Kafka AdminClient: {e}", file=sys.stderr)
        return False

    print(f"[*] Querying cluster metadata at '{broker}' (timeout={timeout}s)...")
    start_time = time.time()
    cluster_metadata = None

    # Wait / retry metadata retrieval if broker is just starting up
    while time.time() - start_time < timeout:
        try:
            cluster_metadata = admin_client.list_topics(timeout=5.0)
            if cluster_metadata and cluster_metadata.brokers:
                break
        except Exception:
            pass
        time.sleep(2.0)

    if cluster_metadata is None or not cluster_metadata.brokers:
        print(f"[ERROR] Could not connect to Kafka broker at '{broker}' within {timeout}s.", file=sys.stderr)
        return False

    print(f"[OK] Connected to Kafka cluster. Active brokers: {list(cluster_metadata.brokers.keys())}")

    existing_topic = cluster_metadata.topics.get(topic_name)
    topic_exists = (
        existing_topic is not None
        and existing_topic.error is None
    )

    if topic_exists:
        actual_partitions = len(existing_topic.partitions)
        # Inspect replication factor from partition 0
        first_partition = next(iter(existing_topic.partitions.values()), None)
        actual_replicas = len(first_partition.replicas) if first_partition else 0

        print(
            f"[*] Topic '{topic_name}' already exists: "
            f"partitions={actual_partitions}, replication_factor={actual_replicas}"
        )

        mismatches = []
        if actual_partitions != partitions:
            mismatches.append(f"partitions: actual={actual_partitions} != expected={partitions}")
        if actual_replicas != replication_factor:
            mismatches.append(f"replication_factor: actual={actual_replicas} != expected={replication_factor}")

        if mismatches:
            print(
                f"[MISMATCH ERROR] Configuration mismatch for topic '{topic_name}': {', '.join(mismatches)}",
                file=sys.stderr,
            )
            return False

        print(f"[SUCCESS] Topic '{topic_name}' exists and matches required configuration.")
        return True

    # Topic does not exist; create it
    print(
        f"[*] Creating topic '{topic_name}' with {partitions} partitions and replication factor {replication_factor}..."
    )
    new_topic = NewTopic(
        topic_name,
        num_partitions=partitions,
        replication_factor=replication_factor,
    )

    futures = admin_client.create_topics([new_topic], operation_timeout=timeout)
    future = futures.get(topic_name)

    try:
        future.result()  # Blocks until topic creation finishes
        print(f"[SUCCESS] Topic '{topic_name}' successfully created.")
        return True
    except KafkaException as ke:
        print(f"[ERROR] Failed to create topic '{topic_name}': {ke}", file=sys.stderr)
        return False
    except Exception as ex:
        print(f"[ERROR] Unexpected error during topic creation: {ex}", file=sys.stderr)
        return False


def main():
    args = parse_args()
    success = init_topic(
        broker=args.broker,
        topic_name=args.topic,
        partitions=args.partitions,
        replication_factor=args.replication_factor,
        timeout=args.timeout,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
