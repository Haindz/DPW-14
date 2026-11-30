#!/usr/bin/env python3
"""
CampusFlow Bounded Micro-Batch Kafka Consumer.
Consumes canteen transaction events from Kafka KRaft broker into bounded batches (JSON or Parquet).
Strictly enforces predictable termination (MAX_RECORDS or IDLE_TIMEOUT) to prevent Airflow DAG hanging.
"""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from confluent_kafka import Consumer, KafkaError, KafkaException, TopicPartition
except ImportError:
    print(
        "[ERROR] 'confluent-kafka' is not installed. Please run: pip install confluent-kafka>=2.4.0",
        file=sys.stderr,
    )
    sys.exit(1)

import pandas as pd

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


def save_batch_output(records: List[Dict[str, Any]], destination: str, output_format: str = "json") -> bool:
    """
    Save the consumed batch records to local filesystem or MinIO/S3 object storage.
    Supports JSON and Parquet formats.
    """
    try:
        if destination.startswith("s3://"):
            import boto3

            parts = destination[5:].split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""

            endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
            access_key = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
            secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123")
            region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")

            s3 = boto3.client(
                "s3",
                endpoint_url=endpoint,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=region,
            )

            if output_format.lower() == "json":
                body = json.dumps(records, indent=2, ensure_ascii=False).encode("utf-8")
                s3.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/json")
            elif output_format.lower() == "parquet":
                df = pd.DataFrame(records)
                for col in CANONICAL_COLUMNS:
                    if col not in df.columns:
                        df[col] = None
                df = df[CANONICAL_COLUMNS]
                with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tmp:
                    df.to_parquet(tmp.name, engine="fastparquet", index=False)
                    tmp.flush()
                    with open(tmp.name, "rb") as f:
                        s3.put_object(Bucket=bucket, Key=key, Body=f.read(), ContentType="application/octet-stream")
                    os.unlink(tmp.name)
        else:
            # Local filesystem output
            out_file = Path(destination).resolve()
            out_file.parent.mkdir(parents=True, exist_ok=True)

            if output_format.lower() == "json":
                with open(out_file, "w", encoding="utf-8") as f:
                    json.dump(records, f, indent=2, ensure_ascii=False)
            elif output_format.lower() == "parquet":
                df = pd.DataFrame(records)
                for col in CANONICAL_COLUMNS:
                    if col not in df.columns:
                        df[col] = None
                df = df[CANONICAL_COLUMNS]
                df.to_parquet(out_file, engine="fastparquet", index=False)
            else:
                raise ValueError(f"Unsupported output format: '{output_format}'. Use 'json' or 'parquet'.")

        return True
    except Exception as e:
        print(f"[ERROR] Failed to save output to '{destination}': {e}", file=sys.stderr)
        return False


def consume_bounded_batch(
    broker: str,
    topic: str,
    group_id: str,
    max_records: int = 100,
    timeout_seconds: float = 15.0,
    destination: str = "output/kafka_batch.json",
    output_format: str = "json",
    auto_offset_reset: str = "earliest",
) -> Tuple[bool, str, int, float]:
    """
    Consume messages from Kafka topic in a bounded batch until:
      Condition A: Received max_records messages.
      Condition B: Idle for timeout_seconds with no new messages.
    Saves batch to destination and commits offsets synchronously before exit.
    Returns (success: bool, exit_reason: str, record_count: int, duration: float).
    """
    if max_records <= 0:
        print(f"[ERROR] --max-records must be positive integer, got {max_records}", file=sys.stderr)
        return False, "INVALID_ARGUMENTS", 0, 0.0

    if timeout_seconds <= 0:
        print(f"[ERROR] --timeout-seconds must be positive, got {timeout_seconds}", file=sys.stderr)
        return False, "INVALID_ARGUMENTS", 0, 0.0

    consumer_conf = {
        "bootstrap.servers": broker,
        "group.id": group_id,
        "auto.offset.reset": auto_offset_reset,
        "enable.auto.commit": False,
        "session.timeout.ms": 10000,
        "socket.timeout.ms": 10000,
    }

    try:
        consumer = Consumer(consumer_conf)
        consumer.subscribe([topic])
    except Exception as e:
        print(f"[ERROR] Failed to initialize Kafka Consumer: {e}", file=sys.stderr)
        return False, "INIT_FAILURE", 0, 0.0

    print("[*] Starting Bounded Micro-Batch Kafka Consumer...")
    print(f"    Broker:          {broker}")
    print(f"    Topic:           {topic}")
    print(f"    Consumer Group:  {group_id}")
    print(f"    Max Records:     {max_records}")
    print(f"    Idle Timeout:    {timeout_seconds}s")
    print(f"    Destination:     {destination}")
    print(f"    Output Format:   {output_format}")
    print("------------------------------------------------------------")

    records = []
    exit_reason = None
    start_time = time.time()
    last_msg_time = time.time()

    try:
        while True:
            # Condition A: Reached maximum records
            if len(records) >= max_records:
                exit_reason = "MAX_RECORDS"
                break

            # Condition B: Idle timeout exceeded
            idle_elapsed = time.time() - last_msg_time
            if idle_elapsed >= timeout_seconds:
                exit_reason = "IDLE_TIMEOUT"
                break

            # Dynamic poll timeout (at most 1.0s or remaining idle time)
            remaining_idle = timeout_seconds - idle_elapsed
            poll_timeout = min(1.0, max(0.1, remaining_idle))

            msg = consumer.poll(timeout=poll_timeout)

            if msg is None:
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                else:
                    print(f"[CONSUMER ERROR] {msg.error()}", file=sys.stderr)
                    continue

            # Process valid message
            try:
                payload_dict = json.loads(msg.value().decode("utf-8"))
                records.append(payload_dict)
                last_msg_time = time.time()  # Reset idle timer upon message arrival
            except Exception as e:
                print(f"[WARN] Failed to deserialize JSON payload at offset {msg.offset()}: {e}", file=sys.stderr)

        duration = time.time() - start_time

        # Save batch output
        print(f"[*] Saving {len(records)} records to '{destination}' (format={output_format})...")
        save_success = save_batch_output(records, destination, output_format)
        if not save_success:
            print("[ERROR] Failed to save batch output file.", file=sys.stderr)
            return False, exit_reason or "SAVE_FAILURE", len(records), duration

        # Commit offsets only after output has been saved successfully
        if len(records) > 0:
            try:
                consumer.commit(asynchronous=False)
                print("[*] Consumer offsets successfully committed to Kafka.")
            except Exception as ce:
                print(f"[WARN] Offset commit notice: {ce}", file=sys.stderr)

        print("==================== CONSUMER SUMMARY ======================")
        print(f"Broker:             {broker}")
        print(f"Topic:              {topic}")
        print(f"Consumer Group:     {group_id}")
        print(f"Target Max Records: {max_records}")
        print(f"Records Received:   {len(records)}")
        print(f"Records Saved:      {len(records)}")
        print(f"Exit Reason:        {exit_reason}")
        print(f"Destination:        {destination}")
        print(f"Output Format:      {output_format}")
        print(f"Total Duration:     {duration:.2f}s")
        print("Status:             SUCCESS")
        print("============================================================")

        return True, exit_reason, len(records), duration

    finally:
        consumer.close()


def main():
    parser = argparse.ArgumentParser(
        description="Bounded Micro-Batch Kafka Consumer for CampusFlow platform.",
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
        help="Target Kafka topic to consume from",
    )
    parser.add_argument(
        "--max-records",
        type=int,
        default=100,
        help="Maximum records to consume before stopping",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=15.0,
        help="Maximum idle time in seconds waiting for new messages",
    )
    parser.add_argument(
        "--output-format",
        type=str,
        choices=["json", "parquet"],
        default="json",
        help="Output file format (json or parquet)",
    )
    parser.add_argument(
        "--destination",
        type=str,
        default="output/kafka_batch.json",
        help="Destination path (local file path or s3:// URI)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Alias for --destination for backward compatibility",
    )
    parser.add_argument(
        "--group-id",
        type=str,
        default="campusflow-bounded-consumer",
        help="Consumer group ID",
    )
    parser.add_argument(
        "--auto-offset-reset",
        type=str,
        choices=["earliest", "latest"],
        default="earliest",
        help="Offset reset policy if no committed offset is found",
    )

    args = parser.parse_args()

    # If --output is specified, it overrides --destination
    target_destination = args.output if args.output is not None else args.destination

    success, exit_reason, count, duration = consume_bounded_batch(
        broker=args.broker,
        topic=args.topic,
        group_id=args.group_id,
        max_records=args.max_records,
        timeout_seconds=args.timeout_seconds,
        destination=target_destination,
        output_format=args.output_format,
        auto_offset_reset=args.auto_offset_reset,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
