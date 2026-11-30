#!/usr/bin/env python3
"""
CampusFlow Real-Time Kafka Event Producer Simulator.
Simulates real-time canteen POS / student card tapping events to Kafka KRaft broker.
Strictly adheres to 01-DATA-DICTIONARY-AND-SCHEMAS.md and Layer 1 contracts.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from confluent_kafka import Producer, KafkaError, KafkaException
except ImportError:
    print(
        "[ERROR] 'confluent-kafka' is not installed. Please install with: pip install confluent-kafka>=2.4.0",
        file=sys.stderr,
    )
    sys.exit(1)

from api.app.generator import generate_single_transaction
from api.app.models import CanteenTransaction, SourceChannelEnum

CANONICAL_COLUMNS = [
    "transaction_id",
    "timestamp",
    "student_id",
    "student_name",
    "campus_major",
    "canteen_stall_id",
    "canteen_stall_name",
    "item_name",
    "item_category",
    "quantity",
    "unit_price",
    "total_amount",
    "payment_method",
    "payment_status",
    "source_channel",
]


class DeliveryTracker:
    """Tracks message delivery confirmations from Kafka broker."""

    def __init__(self):
        self.success_count = 0
        self.failed_count = 0
        self.errors = []

    def callback(self, err, msg):
        if err is not None:
            self.failed_count += 1
            err_str = f"Partition {msg.partition()} error: {err}"
            self.errors.append(err_str)
            print(f"[DELIVERY ERROR] {err_str}", file=sys.stderr)
        else:
            self.success_count += 1


def serialize_canonical_transaction(txn: CanteenTransaction) -> Tuple[bytes, bytes, Dict[str, Any]]:
    """
    Serialize a transaction into Kafka message key and UTF-8 JSON payload.
    Key: student_id bytes (for consistent partitioning per student).
    Value: UTF-8 JSON string containing all 15 canonical fields.
    """
    payload = {
        "transaction_id": txn.transaction_id,
        "timestamp": txn.timestamp,
        "student_id": txn.student_id,
        "student_name": txn.student_name,
        "campus_major": txn.campus_major.value if hasattr(txn.campus_major, "value") else str(txn.campus_major),
        "canteen_stall_id": txn.canteen_stall_id,
        "canteen_stall_name": txn.canteen_stall_name,
        "item_name": txn.item_name,
        "item_category": txn.item_category.value if hasattr(txn.item_category, "value") else str(txn.item_category),
        "quantity": txn.quantity,
        "unit_price": txn.unit_price,
        "total_amount": txn.total_amount,
        "payment_method": txn.payment_method.value if hasattr(txn.payment_method, "value") else str(txn.payment_method),
        "payment_status": txn.payment_status.value if hasattr(txn.payment_status, "value") else str(txn.payment_status),
        "source_channel": SourceChannelEnum.KAFKA_STREAM.value,
    }

    key_bytes = txn.student_id.encode("utf-8")
    val_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return key_bytes, val_bytes, payload


def run_producer(
    broker: str,
    topic: str,
    count: int = 100,
    delay: float = 0.05,
    date_str: Optional[str] = None,
) -> bool:
    """
    Produce synthetic canteen transactions to the specified Kafka broker and topic.
    Returns True if all messages were successfully delivered and acknowledged.
    """
    if count <= 0:
        print(f"[ERROR] --count must be a positive integer, got {count}", file=sys.stderr)
        return False

    if delay < 0:
        print(f"[ERROR] --delay must be non-negative, got {delay}", file=sys.stderr)
        return False

    if date_str is None:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    producer_conf = {
        "bootstrap.servers": broker,
        "client.id": "campusflow-canteen-producer",
        "acks": "all",
        "retries": 3,
        "linger.ms": 5,
        "socket.timeout.ms": 10000,
    }

    try:
        producer = Producer(producer_conf)
    except Exception as e:
        print(f"[ERROR] Failed to initialize Kafka Producer: {e}", file=sys.stderr)
        return False

    tracker = DeliveryTracker()
    print(f"[*] Starting Kafka Producer...")
    print(f"    Broker:        {broker}")
    print(f"    Topic:         {topic}")
    print(f"    Target Count:  {count}")
    print(f"    Interval:      {delay}s")
    print(f"    Event Date:    {date_str}")
    print("------------------------------------------------------------")

    start_time = time.time()
    sample_payloads = []

    for i in range(1, count + 1):
        txn = generate_single_transaction(
            date_str=date_str,
            source_channel=SourceChannelEnum.KAFKA_STREAM,
        )
        key_bytes, val_bytes, payload = serialize_canonical_transaction(txn)

        if len(sample_payloads) < 2:
            sample_payloads.append(payload)

        try:
            producer.produce(
                topic=topic,
                key=key_bytes,
                value=val_bytes,
                on_delivery=tracker.callback,
            )
        except BufferError:
            print("[WARN] Local queue full, serving delivery reports...", file=sys.stderr)
            producer.poll(0.5)
            producer.produce(
                topic=topic,
                key=key_bytes,
                value=val_bytes,
                on_delivery=tracker.callback,
            )

        # Serve delivery report callbacks regularly
        producer.poll(0)

        if delay > 0 and i < count:
            time.sleep(delay)

    # Flush remaining messages from local queue and wait for acknowledgments
    print("[*] Flushing producer buffer to broker...")
    remaining = producer.flush(timeout=30.0)
    duration = time.time() - start_time

    print("==================== DELIVERY SUMMARY ======================")
    print(f"Broker:             {broker}")
    print(f"Topic:              {topic}")
    print(f"Target Messages:    {count}")
    print(f"Successfully Sent:  {tracker.success_count}")
    print(f"Failed Messages:    {tracker.failed_count}")
    print(f"Unflushed Remaining:{remaining}")
    print(f"Total Duration:     {duration:.2f}s")
    print(f"Avg Throughput:     {count / duration:.1f} msgs/sec" if duration > 0 else "N/A")
    print("============================================================")

    if sample_payloads:
        print("[*] Sample Message 1:")
        print(json.dumps(sample_payloads[0], indent=2))

    success = (tracker.failed_count == 0) and (tracker.success_count == count) and (remaining == 0)
    if success:
        print(f"[SUCCESS] All {count} messages confirmed delivered to Kafka.")
    else:
        print(
            f"[ERROR] Delivery incomplete! Success: {tracker.success_count}/{count}, Failed: {tracker.failed_count}",
            file=sys.stderr,
        )

    return success


def main():
    parser = argparse.ArgumentParser(
        description="Stream synthetic canteen transactions to Kafka topic.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--broker",
        type=str,
        default=os.getenv("KAFKA_BROKER_EXTERNAL", "localhost:9092"),
        help="Kafka bootstrap server address",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=os.getenv("KAFKA_TOPIC_TRANSACTIONS", "campusflow.canteen.transactions"),
        help="Target Kafka topic",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of synthetic transactions to stream",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.05,
        help="Delay interval between messages in seconds",
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Transaction date filter (YYYY-MM-DD)",
    )

    args = parser.parse_args()
    ok = run_producer(
        broker=args.broker,
        topic=args.topic,
        count=args.count,
        delay=args.delay,
        date_str=args.date,
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
