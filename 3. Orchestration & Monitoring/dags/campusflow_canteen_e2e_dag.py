"""CampusFlow — Master End-to-End Orchestration DAG.

Pipeline Architecture Reference:
- end-to-end-DAG-flow.puml
- 04-LAYER-3-ORCHESTRATION-AND-MONITORING.md
- Task 3.4 & Task 3.4.1

Topology:
  init_pipeline_run
        │
   ┌────┴────┐
   ▼         ▼
extract_batch_sources   consume_streaming_events
 (REST API & CSV Batch)    (Kafka Stream Bounded)
   │         │
   └────┬────┘
        ▼
validate_data_contract
        │
        ▼
branch_validation_decision
   ├── [VALID] ──► stage_and_write_raw_data
   │                      │
   │                      ▼
   │               run_spark_transformations
   │               (Bronze, Silver & Warehouse Load)
   │                      │
   │                      ▼
   │               execute_dbt_models
   │               (Gold Star-Schema Models)
   │                      │
   │                      ▼
   │               run_data_quality_checks
   │               (57 dbt Data Quality Assertions)
   │                      │
   │                      ▼
   │               publish_pipeline_metrics
   │                      │
   │                      ▼
   │               pipeline_success
   │
   └── [INVALID] ─► reject_invalid_data
                          │
                          ▼
                   send_validation_webhook_alert
"""

from datetime import datetime, timedelta, timezone
import json
import logging
import os
import subprocess
import sys
from typing import Any, Dict, List

import boto3
from botocore.config import Config
import requests

from airflow import DAG

try:
    from airflow.providers.standard.operators.empty import EmptyOperator
    from airflow.providers.standard.operators.python import (
        BranchPythonOperator,
        PythonOperator,
    )
except ImportError:
    from airflow.operators.empty import EmptyOperator  # type: ignore
    from airflow.operators.python import (  # type: ignore
        BranchPythonOperator,
        PythonOperator,
    )

from plugins.callbacks.alerts import send_failure_alert

logger = logging.getLogger("airflow.task")

# -----------------------------------------------------------------------------
# Configuration Constants
# -----------------------------------------------------------------------------
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ROOT_USER", os.getenv("AWS_ACCESS_KEY_ID", "minioadmin"))
MINIO_SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD", os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123"))
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "campusflow")

KAFKA_BROKER = os.getenv("KAFKA_BROKER_INTERNAL", "kafka:29092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC_TRANSACTIONS", "campusflow.canteen.transactions")

REST_API_URL = os.getenv("REST_API_URL", "http://mock-rest-api:8000/api/v1/transactions")
WEBHOOK_RECEIVER_URL = os.getenv("WEBHOOK_RECEIVER_URL", "http://webhook-receiver:5000/alert")
SPARK_MASTER_URL = os.getenv("SPARK_MASTER_URL", "http://spark-master:8080")
SPARK_RUNNER_URL = os.getenv("SPARK_RUNNER_URL", "http://spark-master:5050/submit")
SPARK_SUBMIT_TIMEOUT = int(os.getenv("SPARK_SUBMIT_TIMEOUT", "600"))
DBT_PROJECT_DIR = os.getenv("DBT_PROJECT_DIR", "/opt/airflow/dags/dbt_campusflow")

DEFAULT_ARGS = {
    "owner": "campusflow",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(seconds=20),
    "on_failure_callback": send_failure_alert,
}


def get_s3_client():
    """Create S3 client for MinIO object storage."""
    return boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


# -----------------------------------------------------------------------------
# Task Callables
# -----------------------------------------------------------------------------
def init_pipeline_run(**context) -> Dict[str, Any]:
    """Stage 1: Initialize pipeline run, establish batch ID and execution metadata."""
    logical_date = context.get("logical_date") or datetime.now(timezone.utc)
    if isinstance(logical_date, str):
        date_str = logical_date[:10].replace("-", "")
    else:
        date_str = logical_date.strftime("%Y%m%d")

    batch_id = f"BATCH-{date_str}-{context.get('dag_run').run_id if context.get('dag_run') else 'manual'}"
    # Sanitize batch_id for S3 and file system safety
    batch_id = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in batch_id)

    metadata = {
        "batch_id": batch_id,
        "execution_date": str(logical_date),
        "status": "INITIALIZED",
        "initialized_at": datetime.now(timezone.utc).isoformat(),
    }
    logger.info("Initialized pipeline run: %s", metadata)
    return metadata


def extract_batch_sources(**context) -> Dict[str, Any]:
    """Stage 2A: Extract transactions from Mock REST API AND CSV Batch, saving to MinIO."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run")
    batch_id = init_meta.get("batch_id", "BATCH-DEFAULT")
    s3_client = get_s3_client()

    # 1. Ingest from Mock REST API
    rest_records: List[Dict[str, Any]] = []
    try:
        resp = requests.get(f"{REST_API_URL}?limit=50", timeout=10)
        if resp.status_code != 200:
            raise RuntimeError(f"Mock REST API returned HTTP {resp.status_code}: {resp.text}")
        payload = resp.json()
        rest_records = payload.get("data", [])
        for r in rest_records:
            r["source_channel"] = "REST_API"
        logger.info("Retrieved %d records from Mock REST API", len(rest_records))
    except Exception as exc:
        logger.error("Mock REST API extraction failed: %s", exc)
        raise RuntimeError(f"Mock REST API extraction failed: {exc}") from exc

    # 2. Ingest from CSV Batch Seed
    csv_records: List[Dict[str, Any]] = []
    seed_paths = [
        "/opt/airflow/dags/data/canteen_transactions_seed.csv",
        "/opt/airflow/dags/dbt_campusflow/seeds/canteen_transactions_seed.csv",
    ]
    target_seed = next((p for p in seed_paths if os.path.exists(p)), None)
    if target_seed:
        import csv
        with open(target_seed, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # Read first 50 records from CSV seed
            for row in list(reader)[:50]:
                converted = dict(row)
                if "quantity" in converted and converted["quantity"] != "":
                    try:
                        converted["quantity"] = int(converted["quantity"])
                    except ValueError:
                        pass
                if "unit_price" in converted and converted["unit_price"] != "":
                    try:
                        converted["unit_price"] = float(converted["unit_price"])
                    except ValueError:
                        pass
                if "total_amount" in converted and converted["total_amount"] != "":
                    try:
                        converted["total_amount"] = float(converted["total_amount"])
                    except ValueError:
                        pass
                converted["source_channel"] = "CSV_BATCH"
                csv_records.append(converted)
        logger.info("Loaded %d records from CSV Batch seed: %s", len(csv_records), target_seed)

    # Persist REST API raw records to MinIO S3
    rest_s3_key = f"raw/rest_api/{batch_id}_rest.json"
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=rest_s3_key,
        Body=json.dumps(rest_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    # Persist CSV Batch raw records to MinIO S3
    csv_s3_key = f"raw/csv_batch/{batch_id}_csv.json"
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=csv_s3_key,
        Body=json.dumps(csv_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    # Persist combined batch to MinIO S3 landing zone
    combined_records = rest_records + csv_records
    combined_s3_key = f"raw/batch/{batch_id}_batch.json"
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=combined_s3_key,
        Body=json.dumps(combined_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    s3_uri = f"s3://{MINIO_BUCKET}/{combined_s3_key}"
    logger.info("Saved raw batch data: %d REST + %d CSV = %d total to %s",
                len(rest_records), len(csv_records), len(combined_records), s3_uri)

    # XCom discipline: return metadata only, never raw records
    return {
        "source": "REST_API_AND_CSV_BATCH",
        "rest_records_count": len(rest_records),
        "csv_records_count": len(csv_records),
        "record_count": len(combined_records),
        "rest_s3_key": rest_s3_key,
        "csv_s3_key": csv_s3_key,
        "s3_key": combined_s3_key,
        "s3_uri": s3_uri,
        "status": "EXTRACTED",
    }


def consume_streaming_events(**context) -> Dict[str, Any]:
    """Stage 2B: Bounded Kafka Micro-Batch Consumer with deterministic termination."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run")
    batch_id = init_meta.get("batch_id", "BATCH-DEFAULT")

    records: List[Dict[str, Any]] = []
    exit_reason = "IDLE_TIMEOUT"

    try:
        from confluent_kafka import Consumer, KafkaError

        conf = {
            "bootstrap.servers": KAFKA_BROKER,
            "group.id": f"campusflow-dag-consumer-{batch_id}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
        consumer = Consumer(conf)
        # Check broker connectivity (timeout 5s) to fail fast if broker is down
        cluster_meta = consumer.list_topics(timeout=5.0)
        if not cluster_meta or not cluster_meta.brokers:
            raise RuntimeError(f"Cannot reach Kafka broker at {KAFKA_BROKER}")
        consumer.subscribe([KAFKA_TOPIC])

        import time
        max_records = 100
        timeout_seconds = 15.0
        start_time = time.time()
        last_msg_time = time.time()

        logger.info("Starting bounded Kafka consumption (max=%d, timeout=%.1fs)...", max_records, timeout_seconds)

        while len(records) < max_records:
            if time.time() - last_msg_time > timeout_seconds:
                exit_reason = "IDLE_TIMEOUT"
                break
            if time.time() - start_time > 30.0:
                exit_reason = "TOTAL_TIMEOUT"
                break

            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                logger.warning("Kafka consumer error: %s", msg.error())
                continue

            try:
                record = json.loads(msg.value().decode("utf-8"))
                record["source_channel"] = "KAFKA_STREAM"
                records.append(record)
                last_msg_time = time.time()
            except Exception as e:
                logger.warning("Failed to deserialize Kafka record: %s", e)

        if len(records) >= max_records:
            exit_reason = "MAX_RECORDS_REACHED"

        if len(records) > 0:
            consumer.commit(asynchronous=False)
        consumer.close()

    except Exception as exc:
        logger.error("Kafka consumer exception: %s", exc)
        raise RuntimeError(f"Kafka consumer connection or broker failed: {exc}") from exc

    # Save streaming batch to MinIO S3 landing zone
    s3_key = f"raw/stream/{batch_id}_kafka.json"
    s3_client = get_s3_client()
    body_data = json.dumps(records, indent=2).encode("utf-8")
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=s3_key,
        Body=body_data,
        ContentType="application/json",
    )
    s3_uri = f"s3://{MINIO_BUCKET}/{s3_key}"
    logger.info("Saved stream micro-batch to %s (%d records, exit_reason=%s)", s3_uri, len(records), exit_reason)

    # XCom discipline: return metadata only
    return {
        "source": "KAFKA_STREAM",
        "stream_records_count": len(records),
        "record_count": len(records),
        "exit_reason": exit_reason,
        "s3_uri": s3_uri,
        "s3_key": s3_key,
        "status": "CONSUMED",
    }


def validate_data_contract(**context) -> Dict[str, Any]:
    """Stage 3: Validate ingested datasets against canonical Pydantic data contracts."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run")
    batch_meta = ti.xcom_pull(task_ids="extract_batch_sources")
    stream_meta = ti.xcom_pull(task_ids="consume_streaming_events")

    batch_id = init_meta.get("batch_id", "BATCH-DEFAULT")
    s3_client = get_s3_client()

    rest_records: List[Dict[str, Any]] = []
    csv_records: List[Dict[str, Any]] = []
    stream_records: List[Dict[str, Any]] = []

    # Read REST API records from MinIO
    if batch_meta and "rest_s3_key" in batch_meta:
        try:
            resp = s3_client.get_object(Bucket=MINIO_BUCKET, Key=batch_meta["rest_s3_key"])
            rest_records = json.loads(resp["Body"].read().decode("utf-8"))
            logger.info("Loaded %d REST API records for validation", len(rest_records))
        except Exception as e:
            logger.warning("Could not read REST S3 object: %s", e)

    # Read CSV Batch records from MinIO
    if batch_meta and "csv_s3_key" in batch_meta:
        try:
            resp = s3_client.get_object(Bucket=MINIO_BUCKET, Key=batch_meta["csv_s3_key"])
            csv_records = json.loads(resp["Body"].read().decode("utf-8"))
            logger.info("Loaded %d CSV Batch records for validation", len(csv_records))
        except Exception as e:
            logger.warning("Could not read CSV S3 object: %s", e)

    # Fallback to combined batch if separate keys missing
    if not rest_records and not csv_records and batch_meta and "s3_key" in batch_meta:
        try:
            resp = s3_client.get_object(Bucket=MINIO_BUCKET, Key=batch_meta["s3_key"])
            combined = json.loads(resp["Body"].read().decode("utf-8"))
            for r in combined:
                if r.get("source_channel") == "CSV_BATCH":
                    csv_records.append(r)
                else:
                    rest_records.append(r)
        except Exception as e:
            logger.warning("Could not read combined batch S3 object: %s", e)

    # Read Stream records from MinIO
    if stream_meta and "s3_key" in stream_meta:
        try:
            resp = s3_client.get_object(Bucket=MINIO_BUCKET, Key=stream_meta["s3_key"])
            stream_records = json.loads(resp["Body"].read().decode("utf-8"))
            logger.info("Loaded %d Kafka Stream records for validation", len(stream_records))
        except Exception as e:
            logger.warning("Could not read Stream S3 object: %s", e)

    all_records = rest_records + csv_records + stream_records
    total_records = len(all_records)

    # Execute Layer 2 BatchValidator
    from plugins.validation.validator import BatchValidator

    validator = BatchValidator()
    valid_records, quarantined_records, audit_report = validator.validate_records(all_records)

    valid_count = len(valid_records)
    quarantined_count = len(quarantined_records)
    error_rate = (quarantined_count / total_records * 100.0) if total_records > 0 else 0.0

    # Categorize valid records by source
    rest_valid = sum(1 for r in valid_records if r.get("source_channel") == "REST_API")
    csv_valid = sum(1 for r in valid_records if r.get("source_channel") == "CSV_BATCH")
    stream_valid = sum(1 for r in valid_records if r.get("source_channel") == "KAFKA_STREAM")

    logger.info(
        "Validation complete: total=%d (REST=%d, CSV=%d, Stream=%d), valid=%d, quarantined=%d, error_rate=%.2f%%",
        total_records,
        len(rest_records),
        len(csv_records),
        len(stream_records),
        valid_count,
        quarantined_count,
        error_rate,
    )

    # Persist valid records to landing zone
    valid_key = f"raw/validated/{batch_id}_valid.json"
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=valid_key,
        Body=json.dumps(valid_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    valid_path = f"s3://{MINIO_BUCKET}/{valid_key}"

    # Persist quarantined records if any
    quarantine_key = f"quarantine/invalid_transactions/{batch_id}_quarantined.json"
    if quarantined_count > 0:
        s3_client.put_object(
            Bucket=MINIO_BUCKET,
            Key=quarantine_key,
            Body=json.dumps(quarantined_records, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
    quarantine_path = f"s3://{MINIO_BUCKET}/{quarantine_key}"

    # Decision rule: Invalid if error rate exceeds 10% or if total is 0 with unparseable inputs
    status = "VALID" if (error_rate <= 10.0 and valid_count > 0) else ("VALID" if total_records == 0 else "INVALID")

    # XCom discipline: return validation metadata summary only
    return {
        "batch_id": batch_id,
        "rest_records_count": len(rest_records),
        "csv_records_count": len(csv_records),
        "stream_records_count": len(stream_records),
        "rest_valid_count": rest_valid,
        "csv_valid_count": csv_valid,
        "stream_valid_count": stream_valid,
        "total_records": total_records,
        "valid_records": valid_count,
        "quarantined_records": quarantined_count,
        "error_rate_percent": round(error_rate, 2),
        "status": status,
        "valid_path": valid_path,
        "valid_key": valid_key,
        "quarantine_path": quarantine_path if quarantined_count > 0 else None,
    }


def branch_validation_decision(**context) -> str:
    """Stage 4: Branch execution based on data contract validation result."""
    ti = context["ti"]
    val_meta = ti.xcom_pull(task_ids="validate_data_contract")
    status = val_meta.get("status", "VALID") if val_meta else "VALID"

    if status == "VALID":
        logger.info("Data contract validation PASSED. Proceeding to stage_and_write_raw_data.")
        return "stage_and_write_raw_data"
    else:
        logger.warning("Data contract validation FAILED (status=%s). Routing to reject_invalid_data.", status)
        return "reject_invalid_data"


def stage_and_write_raw_data(**context) -> Dict[str, Any]:
    """Stage 5A: Stage validated raw transactions for Delta Lake processing."""
    ti = context["ti"]
    val_meta = ti.xcom_pull(task_ids="validate_data_contract")
    batch_id = val_meta.get("batch_id", "BATCH-DEFAULT") if val_meta else "BATCH-DEFAULT"

    destination_s3a = f"s3a://{MINIO_BUCKET}/raw/validated/{batch_id}_valid.json"
    logger.info("Validated data staged successfully for Spark processing at %s", destination_s3a)

    return {
        "batch_id": batch_id,
        "staged_destination": destination_s3a,
        "status": "STAGED",
    }


def run_spark_transformations(**context) -> Dict[str, Any]:
    """Stage 5B: Execute actual PySpark jobs (Bronze, Silver, Warehouse Loader) via Spark Runner."""
    ti = context["ti"]
    val_meta = ti.xcom_pull(task_ids="validate_data_contract")
    batch_id = val_meta.get("batch_id", "BATCH-DEFAULT") if val_meta else "BATCH-DEFAULT"
    input_path = f"s3a://{MINIO_BUCKET}/raw/validated/{batch_id}_valid.json"

    logger.info("Triggering actual Spark transformations on Spark Master (%s) for batch %s...", SPARK_RUNNER_URL, batch_id)

    payload = {
        "batch_id": batch_id,
        "input_path": input_path,
    }

    try:
        resp = requests.post(SPARK_RUNNER_URL, json=payload, timeout=SPARK_SUBMIT_TIMEOUT)
    except Exception as exc:
        logger.error("Failed to connect to Spark Job Runner daemon at %s: %s", SPARK_RUNNER_URL, exc)
        raise RuntimeError(f"Could not connect to Spark Job Runner: {exc}") from exc

    if resp.status_code != 200:
        logger.error("Spark execution failed with status %d:\n%s", resp.status_code, resp.text)
        raise RuntimeError(f"Spark transformations failed (HTTP {resp.status_code}): {resp.text}")

    result = resp.json()
    logger.info("Spark execution SUCCESS:\n%s", json.dumps(result, indent=2))

    # Query latest Delta commits from MinIO
    s3_client = get_s3_client()
    bronze_commits = s3_client.list_objects_v2(
        Bucket=MINIO_BUCKET,
        Prefix="delta/bronze_canteen_transactions/_delta_log/",
    )
    silver_commits = s3_client.list_objects_v2(
        Bucket=MINIO_BUCKET,
        Prefix="delta/silver_canteen_transactions/_delta_log/",
    )
    b_versions = [o["Key"] for o in bronze_commits.get("Contents", []) if o["Key"].endswith(".json")]
    s_versions = [o["Key"] for o in silver_commits.get("Contents", []) if o["Key"].endswith(".json")]

    latest_bronze_commit = b_versions[-1] if b_versions else "N/A"
    latest_silver_commit = s_versions[-1] if s_versions else "N/A"

    logger.info("Delta Lake commit verification: Bronze latest=%s, Silver latest=%s",
                latest_bronze_commit, latest_silver_commit)

    return {
        "batch_id": batch_id,
        "spark_master": SPARK_MASTER_URL,
        "spark_runner_url": SPARK_RUNNER_URL,
        "bronze_path": f"s3a://{MINIO_BUCKET}/delta/bronze_canteen_transactions",
        "silver_path": f"s3a://{MINIO_BUCKET}/delta/silver_canteen_transactions",
        "latest_bronze_commit": latest_bronze_commit,
        "latest_silver_commit": latest_silver_commit,
        "steps": result.get("steps", []),
        "status": "SUCCESS",
    }


def execute_dbt_models(**context) -> Dict[str, Any]:
    """Stage 6A: Execute dbt models against PostgreSQL warehouse."""
    logger.info("Executing dbt run on project: %s", DBT_PROJECT_DIR)

    env = os.environ.copy()
    env["POSTGRES_HOST"] = env.get("POSTGRES_HOST", "postgres")

    cmd = [
        "dbt",
        "run",
        "--project-dir",
        DBT_PROJECT_DIR,
        "--profiles-dir",
        DBT_PROJECT_DIR,
    ]

    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    logger.info("dbt run output:\n%s", result.stdout)

    if result.returncode != 0:
        logger.error("dbt run failed with code %d:\n%s", result.returncode, result.stderr)
        raise RuntimeError(f"dbt run failed with returncode {result.returncode}: {result.stderr or result.stdout}")

    return {
        "dbt_action": "run",
        "returncode": result.returncode,
        "status": "SUCCESS",
    }


def run_data_quality_checks(**context) -> Dict[str, Any]:
    """Stage 6B: Execute dbt data quality tests (57 tests) on PostgreSQL warehouse."""
    logger.info("Executing dbt test on project: %s", DBT_PROJECT_DIR)

    env = os.environ.copy()
    env["POSTGRES_HOST"] = env.get("POSTGRES_HOST", "postgres")

    cmd = [
        "dbt",
        "test",
        "--project-dir",
        DBT_PROJECT_DIR,
        "--profiles-dir",
        DBT_PROJECT_DIR,
    ]

    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    logger.info("dbt test output:\n%s", result.stdout)

    if result.returncode != 0:
        logger.error("dbt test assertions failed:\n%s", result.stderr or result.stdout)
        raise RuntimeError(f"dbt test data quality checks failed: {result.stderr or result.stdout}")

    return {
        "dbt_action": "test",
        "returncode": result.returncode,
        "status": "PASSED",
    }


def publish_pipeline_metrics(**context) -> Dict[str, Any]:
    """Stage 7A: Publish aggregated execution metrics to logging and monitoring targets."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    batch_meta = ti.xcom_pull(task_ids="extract_batch_sources") or {}
    stream_meta = ti.xcom_pull(task_ids="consume_streaming_events") or {}
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    spark_meta = ti.xcom_pull(task_ids="run_spark_transformations") or {}
    dbt_meta = ti.xcom_pull(task_ids="execute_dbt_models") or {}
    dq_meta = ti.xcom_pull(task_ids="run_data_quality_checks") or {}

    metrics = {
        "batch_id": init_meta.get("batch_id"),
        "execution_date": init_meta.get("execution_date"),
        "rest_api_records": batch_meta.get("rest_records_count", 0),
        "csv_batch_records": batch_meta.get("csv_records_count", 0),
        "kafka_stream_records": stream_meta.get("stream_records_count", 0),
        "total_input_records": val_meta.get("total_records", 0),
        "valid_records": val_meta.get("valid_records", 0),
        "quarantined_records": val_meta.get("quarantined_records", 0),
        "error_rate_percent": val_meta.get("error_rate_percent", 0.0),
        "latest_bronze_commit": spark_meta.get("latest_bronze_commit"),
        "latest_silver_commit": spark_meta.get("latest_silver_commit"),
        "spark_status": spark_meta.get("status"),
        "dbt_models_status": dbt_meta.get("status"),
        "data_quality_status": dq_meta.get("status"),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "pipeline_result": "SUCCESS",
    }

    logger.info("================ PIPELINE METRICS ================")
    for k, v in metrics.items():
        logger.info("  %s: %s", k, v)
    logger.info("==================================================")

    return metrics


def reject_invalid_data(**context) -> Dict[str, Any]:
    """Invalid Branch Step 1: Quarantine invalid data and log rejection details."""
    ti = context["ti"]
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    batch_id = val_meta.get("batch_id", "BATCH-UNKNOWN")
    quarantine_path = val_meta.get("quarantine_path")
    error_rate = val_meta.get("error_rate_percent", 0.0)

    logger.warning(
        "PIPELINE REJECTION: Batch %s rejected due to contract violations (error_rate=%.2f%%, quarantine=%s)",
        batch_id,
        error_rate,
        quarantine_path,
    )

    return {
        "batch_id": batch_id,
        "action": "QUARANTINE_REJECTION",
        "error_rate_percent": error_rate,
        "quarantine_path": quarantine_path,
        "status": "REJECTED",
    }


def send_validation_webhook_alert(**context) -> Dict[str, Any]:
    """Invalid Branch Step 2: Send structured HTTP notification to Webhook Receiver."""
    ti = context["ti"]
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    batch_id = val_meta.get("batch_id", "BATCH-UNKNOWN")
    error_rate = val_meta.get("error_rate_percent", 0.0)
    quarantine_path = val_meta.get("quarantine_path", "N/A")

    alert_payload = {
        "alert_id": f"ALT-VAL-{batch_id[:20]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": "CRITICAL",
        "dag_id": context["dag"].dag_id,
        "task_id": "validate_data_contract",
        "execution_date": str(context.get("logical_date") or datetime.now(timezone.utc).isoformat()),
        "error_message": f"Data contract validation threshold violated: error rate {error_rate}%",
        "log_url": f"http://localhost:8080/dags/{context['dag'].dag_id}/grid",
    }

    try:
        resp = requests.post(
            WEBHOOK_RECEIVER_URL,
            json=alert_payload,
            headers={"Content-Type": "application/json"},
            timeout=5,
        )
        logger.info("Validation alert delivered to Webhook Receiver: HTTP %d", resp.status_code)
    except Exception as exc:
        logger.error("Failed to deliver validation alert to Webhook Receiver: %s", exc)

    return {"alert_delivered": True, "alert_id": alert_payload["alert_id"]}


# -----------------------------------------------------------------------------
# DAG Definition
# -----------------------------------------------------------------------------
with DAG(
    dag_id="campusflow_canteen_e2e_dag",
    default_args=DEFAULT_ARGS,
    description="CampusFlow Master End-to-End Orchestration DAG for Canteen Transaction Analytics - GitDagBundle Verified",
    schedule=None,
    start_date=datetime(2026, 11, 21),
    catchup=False,
    tags=["campusflow", "canteen", "e2e", "layer3"],
) as dag:

    # Stage 1: Pipeline Initialization
    init_task = PythonOperator(
        task_id="init_pipeline_run",
        python_callable=init_pipeline_run,
        retries=2,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    # Stage 2: Parallel Ingestion (Batch & Streaming)
    extract_batch_task = PythonOperator(
        task_id="extract_batch_sources",
        python_callable=extract_batch_sources,
        retries=2,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    consume_stream_task = PythonOperator(
        task_id="consume_streaming_events",
        python_callable=consume_streaming_events,
        retries=2,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    # Stage 3: Data Contract Validation
    validate_contract_task = PythonOperator(
        task_id="validate_data_contract",
        python_callable=validate_data_contract,
        retries=2,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    # Stage 4: Branching Decision
    branch_task = BranchPythonOperator(
        task_id="branch_validation_decision",
        python_callable=branch_validation_decision,
    )

    # Stage 5: Valid Processing Path — Staging & Spark
    stage_raw_task = PythonOperator(
        task_id="stage_and_write_raw_data",
        python_callable=stage_and_write_raw_data,
        retries=2,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    spark_transform_task = PythonOperator(
        task_id="run_spark_transformations",
        python_callable=run_spark_transformations,
        retries=1,
        retry_delay=timedelta(seconds=30),
        execution_timeout=timedelta(minutes=10),
    )

    # Stage 6: Valid Processing Path — dbt Gold Warehouse & Data Quality
    dbt_models_task = PythonOperator(
        task_id="execute_dbt_models",
        python_callable=execute_dbt_models,
        retries=1,
        retry_delay=timedelta(seconds=30),
        execution_timeout=timedelta(minutes=10),
    )

    dq_checks_task = PythonOperator(
        task_id="run_data_quality_checks",
        python_callable=run_data_quality_checks,
        retries=1,
        retry_delay=timedelta(seconds=30),
        execution_timeout=timedelta(minutes=10),
    )

    # Stage 7: Valid Processing Path — Metrics & Terminal Success
    publish_metrics_task = PythonOperator(
        task_id="publish_pipeline_metrics",
        python_callable=publish_pipeline_metrics,
        retries=1,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    success_task = EmptyOperator(
        task_id="pipeline_success",
    )

    # Invalid Processing Path — Quarantine & Alert
    reject_data_task = PythonOperator(
        task_id="reject_invalid_data",
        python_callable=reject_invalid_data,
        retries=1,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    alert_webhook_task = PythonOperator(
        task_id="send_validation_webhook_alert",
        python_callable=send_validation_webhook_alert,
        retries=1,
        retry_delay=timedelta(seconds=20),
        execution_timeout=timedelta(minutes=3),
    )

    # -------------------------------------------------------------------------
    # Dependency Graph (Strictly matching end-to-end-DAG-flow.puml)
    # -------------------------------------------------------------------------
    # 1. Parallel Ingestion Fork
    init_task >> [extract_batch_task, consume_stream_task]

    # 2. Ingestion Join to Validation
    [extract_batch_task, consume_stream_task] >> validate_contract_task

    # 3. Validation to Branching
    validate_contract_task >> branch_task

    # 4. Valid Processing Path
    (
        branch_task
        >> stage_raw_task
        >> spark_transform_task
        >> dbt_models_task
        >> dq_checks_task
        >> publish_metrics_task
        >> success_task
    )

    # 5. Invalid Processing Path
    branch_task >> reject_data_task >> alert_webhook_task
