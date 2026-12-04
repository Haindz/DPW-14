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
from typing import Any, Dict, List, Optional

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


def _get_run_conf(context: Dict[str, Any]) -> Dict[str, Any]:
    """Safely extract dag_run.conf dictionary."""
    dag_run = context.get("dag_run")
    if dag_run and isinstance(getattr(dag_run, "conf", None), dict):
        return dict(dag_run.conf)
    return {}


def _resolve_limit(raw_val: Any, default_val: int) -> int:
    """Resolve source limit semantics: None->default, 0->disable, >0->limit, -1->all."""
    if raw_val is None:
        return default_val
    val = int(raw_val)
    if val < -1:
        raise ValueError(f"Limit must be >= -1 (0 disables, -1 means all), got {raw_val!r}")
    return val


def _sanitize_namespace(raw_ns: Any) -> Optional[str]:
    if not raw_ns or not isinstance(raw_ns, str):
        return None
    cleaned = "/".join(seg for seg in raw_ns.strip().strip("/").split("/") if seg and seg not in (".", ".."))
    return cleaned or None


def _ns_key(namespace: Optional[str], key: str) -> str:
    return f"{namespace}/{key}" if namespace else key


def _parse_s3_uri_or_key(input_path: str) -> tuple[str, str]:
    if input_path.startswith("s3://") or input_path.startswith("s3a://"):
        without_scheme = input_path.split("://", 1)[1]
        bucket, key = without_scheme.split("/", 1)
        return bucket, key
    return MINIO_BUCKET, input_path.lstrip("/")


# -----------------------------------------------------------------------------
# Task Callables
# -----------------------------------------------------------------------------
def init_pipeline_run(**context) -> Dict[str, Any]:
    """Stage 1: Initialize pipeline run, establish batch ID and execution metadata."""
    conf = _get_run_conf(context)
    logical_date = context.get("logical_date") or datetime.now(timezone.utc)
    if isinstance(logical_date, str):
        date_str = logical_date[:10].replace("-", "")
    else:
        date_str = logical_date.strftime("%Y%m%d")

    default_batch = f"BATCH-{date_str}-{context.get('dag_run').run_id if context.get('dag_run') else 'manual'}"
    raw_batch = conf.get("batch_id") or default_batch
    # Sanitize batch_id for S3 and file system safety
    batch_id = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(raw_batch))

    output_namespace = _sanitize_namespace(conf.get("output_namespace"))
    validation_mode = str(conf.get("validation_mode") or "baseline").strip().lower()
    if validation_mode != "baseline":
        raise RuntimeError(
            f"Unsupported validation_mode='{validation_mode}' under Task 8.4.4 scope lock "
            "(only 'baseline' using existing BatchValidator is enabled)."
        )

    default_db = "warehouse_exp_db" if output_namespace else os.getenv("POSTGRES_DB", "warehouse_db")
    db_name = str(conf.get("db_name") or default_db)
    if output_namespace and db_name == "warehouse_db":
        raise ValueError("Refusing to run isolated experiment namespace against production warehouse_db")

    reset_experiment_db = bool(conf.get("reset_experiment_db", bool(output_namespace) and db_name != "warehouse_db"))
    if db_name == "warehouse_db":
        reset_experiment_db = False

    metadata = {
        "batch_id": batch_id,
        "experiment_id": conf.get("experiment_id"),
        "group_id": conf.get("group_id"),
        "scenario_id": conf.get("scenario_id"),
        "input_path": conf.get("input_path"),
        "csv_limit": _resolve_limit(conf.get("csv_limit"), 50),
        "rest_limit": _resolve_limit(conf.get("rest_limit"), 50),
        "kafka_max_records": _resolve_limit(conf.get("kafka_max_records"), 100),
        "validation_mode": validation_mode,
        "max_error_rate_percent": float(conf.get("max_error_rate_percent", 10.0)),
        "output_namespace": output_namespace,
        "db_name": db_name,
        "reset_experiment_db": reset_experiment_db,
        "execution_date": str(logical_date),
        "status": "INITIALIZED",
        "initialized_at": datetime.now(timezone.utc).isoformat(),
    }
    logger.info("Initialized pipeline run: %s", metadata)
    return metadata


def _load_experiment_input_records(input_path: str, csv_limit: int, s3_client) -> List[Dict[str, Any]]:
    """Load experiment records from MinIO (s3:// or relative key) or container path verbatim."""
    raw_text: str
    is_json_hint: bool
    if input_path.startswith(("s3://", "s3a://")) or not os.path.isabs(input_path):
        bucket, key = _parse_s3_uri_or_key(input_path)
        resp = s3_client.get_object(Bucket=bucket, Key=key)
        raw_text = resp["Body"].read().decode("utf-8")
        is_json_hint = key.lower().endswith(".json") or raw_text.lstrip().startswith(("[", "{"))
    else:
        with open(input_path, "r", encoding="utf-8") as f:
            raw_text = f.read()
        is_json_hint = input_path.lower().endswith(".json") or raw_text.lstrip().startswith(("[", "{"))

    if is_json_hint:
        parsed = json.loads(raw_text)
        if isinstance(parsed, list):
            records = list(parsed)
        elif isinstance(parsed, dict) and isinstance(parsed.get("data"), list):
            records = list(parsed["data"])
        elif isinstance(parsed, dict):
            records = [parsed]
        else:
            raise ValueError(f"Unsupported JSON experiment input in '{input_path}'")
    else:
        import csv
        import io
        reader = csv.DictReader(io.StringIO(raw_text))
        records = []
        for row in reader:
            converted = dict(row)
            for int_k in ("quantity",):
                if int_k in converted and converted[int_k] != "":
                    try:
                        converted[int_k] = int(converted[int_k])
                    except ValueError:
                        pass
            for flt_k in ("unit_price", "total_amount"):
                if flt_k in converted and converted[flt_k] != "":
                    try:
                        converted[flt_k] = float(converted[flt_k])
                    except ValueError:
                        pass
            records.append(converted)

    if csv_limit > 0:
        return records[:csv_limit]
    return records  # csv_limit == -1 -> return all available records


def extract_batch_sources(**context) -> Dict[str, Any]:
    """Stage 2A: Extract transactions from Mock REST API AND CSV Batch (or input_path), saving to MinIO."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run")
    batch_id = init_meta.get("batch_id", "BATCH-DEFAULT")
    rest_limit = int(init_meta.get("rest_limit", 50))
    csv_limit = int(init_meta.get("csv_limit", 50))
    input_path = init_meta.get("input_path")
    ns = init_meta.get("output_namespace")
    s3_client = get_s3_client()

    # 1. Ingest from Mock REST API
    rest_records: List[Dict[str, Any]] = []
    if rest_limit == 0:
        logger.info("Mock REST API extraction skipped (rest_limit=0).")
    else:
        eff_rest_limit = 500 if rest_limit == -1 else rest_limit
        try:
            resp = requests.get(f"{REST_API_URL}?limit={eff_rest_limit}", timeout=10)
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

    # 2. Ingest from explicit experiment input_path OR default CSV Batch Seed
    csv_records: List[Dict[str, Any]] = []
    if csv_limit == 0:
        logger.info("CSV/Batch file extraction skipped (csv_limit=0).")
    elif input_path:
        csv_records = _load_experiment_input_records(str(input_path), csv_limit=csv_limit, s3_client=s3_client)
        logger.info("Loaded %d experiment records from input_path=%s (csv_limit=%d)", len(csv_records), input_path, csv_limit)
    else:
        seed_paths = [
            "/opt/airflow/dags/data/canteen_transactions_seed.csv",
            "/opt/airflow/dags/dbt_campusflow/seeds/canteen_transactions_seed.csv",
        ]
        target_seed = next((p for p in seed_paths if os.path.exists(p)), None)
        if target_seed:
            import csv
            with open(target_seed, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader) if csv_limit == -1 else list(reader)[:csv_limit]
                for row in rows:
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
    rest_s3_key = _ns_key(ns, f"raw/rest_api/{batch_id}_rest.json")
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=rest_s3_key,
        Body=json.dumps(rest_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    # Persist CSV Batch raw records to MinIO S3
    csv_s3_key = _ns_key(ns, f"raw/csv_batch/{batch_id}_csv.json")
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=csv_s3_key,
        Body=json.dumps(csv_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    # Persist combined batch to MinIO S3 landing zone
    combined_records = rest_records + csv_records
    combined_s3_key = _ns_key(ns, f"raw/batch/{batch_id}_batch.json")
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
    kafka_max = int(init_meta.get("kafka_max_records", 100))
    ns = init_meta.get("output_namespace")

    records: List[Dict[str, Any]] = []
    exit_reason = "IDLE_TIMEOUT"

    if kafka_max == 0:
        exit_reason = "DISABLED_BY_CONF"
        logger.info("Kafka streaming consumer disabled for batch %s (kafka_max_records=0).", batch_id)
    else:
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
            max_records = 10000 if kafka_max == -1 else kafka_max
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
    s3_key = _ns_key(ns, f"raw/stream/{batch_id}_kafka.json")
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
    ns = init_meta.get("output_namespace")
    max_error_rate = float(init_meta.get("max_error_rate_percent", 10.0))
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

    # Execute Layer 2 BatchValidator (never receives ground truth labels)
    from plugins.validation.validator import BatchValidator

    validator = BatchValidator(batch_id=batch_id)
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

    # Persist valid records to isolated or default landing zone
    valid_key = _ns_key(ns, f"raw/validated/{batch_id}_valid.json")
    s3_client.put_object(
        Bucket=MINIO_BUCKET,
        Key=valid_key,
        Body=json.dumps(valid_records, indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    valid_path = f"s3://{MINIO_BUCKET}/{valid_key}"

    # Persist quarantined records (always persist when isolated namespace is used so artifact exists)
    quarantine_key = _ns_key(ns, f"quarantine/invalid_transactions/{batch_id}_quarantined.json")
    if quarantined_count > 0 or ns:
        s3_client.put_object(
            Bucket=MINIO_BUCKET,
            Key=quarantine_key,
            Body=json.dumps(quarantined_records, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
    quarantine_path = f"s3://{MINIO_BUCKET}/{quarantine_key}"

    # Decision rule: Invalid if error rate exceeds threshold (default 10.0%)
    status = "VALID" if (error_rate <= max_error_rate and valid_count > 0) else ("VALID" if total_records == 0 else "INVALID")

    # XCom discipline: return validation metadata summary only
    return {
        "batch_id": batch_id,
        "output_namespace": ns,
        "rest_records_count": len(rest_records),
        "csv_records_count": len(csv_records),
        "stream_records_count": len(stream_records),
        "rest_valid_count": rest_valid,
        "csv_valid_count": csv_valid,
        "stream_valid_count": stream_valid,
        "total_records": total_records,
        "valid_records": valid_count,
        "quarantined_records": quarantined_count,
        "error_rate_percent": round(error_rate, 4),
        "audit_report": audit_report,
        "status": status,
        "valid_path": valid_path,
        "valid_key": valid_key,
        "quarantine_key": quarantine_key,
        "quarantine_path": quarantine_path if (quarantined_count > 0 or ns) else None,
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
    valid_key = val_meta.get("valid_key") if val_meta else f"raw/validated/{batch_id}_valid.json"

    destination_s3a = f"s3a://{MINIO_BUCKET}/{valid_key}"
    logger.info("Validated data staged successfully for Spark processing at %s", destination_s3a)

    return {
        "batch_id": batch_id,
        "staged_destination": destination_s3a,
        "status": "STAGED",
    }


def run_spark_transformations(**context) -> Dict[str, Any]:
    """Stage 5B: Execute actual PySpark jobs (Bronze, Silver, Warehouse Loader) via Spark Runner."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    batch_id = val_meta.get("batch_id", "BATCH-DEFAULT")
    valid_key = val_meta.get("valid_key") or f"raw/validated/{batch_id}_valid.json"
    ns = init_meta.get("output_namespace")
    db_name = init_meta.get("db_name", "warehouse_db")
    reset_experiment_db = bool(init_meta.get("reset_experiment_db", False))

    input_path = f"s3a://{MINIO_BUCKET}/{valid_key}"
    bronze_prefix = _ns_key(ns, "delta/bronze_canteen_transactions")
    silver_prefix = _ns_key(ns, "delta/silver_canteen_transactions")
    bronze_path = f"s3a://{MINIO_BUCKET}/{bronze_prefix}"
    silver_path = f"s3a://{MINIO_BUCKET}/{silver_prefix}"

    logger.info(
        "Triggering Spark transformations on Spark Master (%s) batch=%s bronze=%s silver=%s db=%s...",
        SPARK_RUNNER_URL, batch_id, bronze_path, silver_path, db_name,
    )

    payload = {
        "batch_id": batch_id,
        "input_path": input_path,
        "bronze_path": bronze_path,
        "silver_path": silver_path,
        "db_name": db_name,
        "reset_staging": reset_experiment_db,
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
        Prefix=f"{bronze_prefix}/_delta_log/",
    )
    silver_commits = s3_client.list_objects_v2(
        Bucket=MINIO_BUCKET,
        Prefix=f"{silver_prefix}/_delta_log/",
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
        "bronze_path": bronze_path,
        "silver_path": silver_path,
        "db_name": db_name,
        "latest_bronze_commit": latest_bronze_commit,
        "latest_silver_commit": latest_silver_commit,
        "steps": result.get("steps", []),
        "status": "SUCCESS",
    }


def _summarize_dbt_run_results() -> Dict[str, Any]:
    """Read dbt target/run_results.json if present and count statuses."""
    rr_path = os.path.join(DBT_PROJECT_DIR, "target", "run_results.json")
    summary: Dict[str, Any] = {"total": 0, "pass": 0, "fail": 0, "error": 0, "warn": 0, "skipped": 0, "failed_nodes": []}
    if not os.path.exists(rr_path):
        return summary
    try:
        with open(rr_path, "r", encoding="utf-8") as f:
            rr = json.load(f)
        for item in rr.get("results", []):
            summary["total"] += 1
            st = str(item.get("status", "")).lower()
            if st in ("pass", "success"):
                summary["pass"] += 1
            elif st in ("fail",):
                summary["fail"] += 1
                summary["failed_nodes"].append(item.get("unique_id"))
            elif st in ("error",):
                summary["error"] += 1
                summary["failed_nodes"].append(item.get("unique_id"))
            elif st in ("warn",):
                summary["warn"] += 1
            elif st in ("skipped",):
                summary["skipped"] += 1
    except Exception as exc:
        summary["parse_error"] = str(exc)
    return summary


def execute_dbt_models(**context) -> Dict[str, Any]:
    """Stage 6A: Execute dbt models against PostgreSQL warehouse."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    db_name = init_meta.get("db_name") or os.getenv("POSTGRES_DB", "warehouse_db")
    reset_experiment_db = bool(init_meta.get("reset_experiment_db", False))
    logger.info("Executing dbt run on project: %s (db=%s, full_refresh=%s)", DBT_PROJECT_DIR, db_name, reset_experiment_db)

    env = os.environ.copy()
    env["POSTGRES_HOST"] = env.get("POSTGRES_HOST", "postgres")
    env["POSTGRES_DB"] = db_name

    cmd = [
        "dbt",
        "run",
        "--project-dir",
        DBT_PROJECT_DIR,
        "--profiles-dir",
        DBT_PROJECT_DIR,
    ]
    if reset_experiment_db and db_name != "warehouse_db":
        cmd.append("--full-refresh")

    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    logger.info("dbt run output:\n%s", result.stdout)
    dbt_summary = _summarize_dbt_run_results()

    if result.returncode != 0:
        logger.error("dbt run failed with code %d:\n%s", result.returncode, result.stderr)
        raise RuntimeError(f"dbt run failed with returncode {result.returncode}: {result.stderr or result.stdout}")

    return {
        "dbt_action": "run",
        "db_name": db_name,
        "returncode": result.returncode,
        "summary": dbt_summary,
        "status": "SUCCESS",
    }


def run_data_quality_checks(**context) -> Dict[str, Any]:
    """Stage 6B: Execute dbt data quality tests on PostgreSQL warehouse."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    batch_id = init_meta.get("batch_id", "BATCH-DEFAULT")
    ns = init_meta.get("output_namespace")
    db_name = init_meta.get("db_name") or os.getenv("POSTGRES_DB", "warehouse_db")
    logger.info("Executing dbt test on project: %s (db=%s)", DBT_PROJECT_DIR, db_name)

    env = os.environ.copy()
    env["POSTGRES_HOST"] = env.get("POSTGRES_HOST", "postgres")
    env["POSTGRES_DB"] = db_name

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
    dbt_summary = _summarize_dbt_run_results()

    if ns:
        s3_client = get_s3_client()
        dbt_key = _ns_key(ns, f"metrics/{batch_id}_dbt_test.json")
        s3_client.put_object(
            Bucket=MINIO_BUCKET,
            Key=dbt_key,
            Body=json.dumps({
                "batch_id": batch_id,
                "db_name": db_name,
                "returncode": result.returncode,
                "summary": dbt_summary,
                "stdout_tail": "\n".join(result.stdout.strip().splitlines()[-30:]) if result.stdout else "",
            }, indent=2).encode("utf-8"),
            ContentType="application/json",
        )

    if result.returncode != 0:
        logger.error("dbt test assertions failed:\n%s", result.stderr or result.stdout)
        raise RuntimeError(f"dbt test data quality checks failed: {result.stderr or result.stdout}")

    return {
        "dbt_action": "test",
        "db_name": db_name,
        "returncode": result.returncode,
        "summary": dbt_summary,
        "status": "PASSED",
    }


def publish_pipeline_metrics(**context) -> Dict[str, Any]:
    """Stage 7A: Publish aggregated execution metrics to logging, MinIO namespace, and XCom."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    batch_meta = ti.xcom_pull(task_ids="extract_batch_sources") or {}
    stream_meta = ti.xcom_pull(task_ids="consume_streaming_events") or {}
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    spark_meta = ti.xcom_pull(task_ids="run_spark_transformations") or {}
    dbt_meta = ti.xcom_pull(task_ids="execute_dbt_models") or {}
    dq_meta = ti.xcom_pull(task_ids="run_data_quality_checks") or {}

    batch_id = init_meta.get("batch_id")
    ns = init_meta.get("output_namespace")

    metrics = {
        "batch_id": batch_id,
        "experiment_id": init_meta.get("experiment_id"),
        "group_id": init_meta.get("group_id"),
        "scenario_id": init_meta.get("scenario_id"),
        "output_namespace": ns,
        "db_name": init_meta.get("db_name"),
        "execution_date": init_meta.get("execution_date"),
        "rest_api_records": batch_meta.get("rest_records_count", 0),
        "csv_batch_records": batch_meta.get("csv_records_count", 0),
        "kafka_stream_records": stream_meta.get("stream_records_count", 0),
        "total_input_records": val_meta.get("total_records", 0),
        "valid_records": val_meta.get("valid_records", 0),
        "quarantined_records": val_meta.get("quarantined_records", 0),
        "error_rate_percent": val_meta.get("error_rate_percent", 0.0),
        "branch_decision": "VALID",
        "valid_s3_key": val_meta.get("valid_key"),
        "quarantine_s3_key": val_meta.get("quarantine_key"),
        "bronze_path": spark_meta.get("bronze_path"),
        "silver_path": spark_meta.get("silver_path"),
        "latest_bronze_commit": spark_meta.get("latest_bronze_commit"),
        "latest_silver_commit": spark_meta.get("latest_silver_commit"),
        "spark_steps": spark_meta.get("steps", []),
        "spark_status": spark_meta.get("status"),
        "dbt_models_status": dbt_meta.get("status"),
        "dbt_run_summary": dbt_meta.get("summary"),
        "data_quality_status": dq_meta.get("status"),
        "dbt_test_summary": dq_meta.get("summary"),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "pipeline_result": "SUCCESS",
    }

    if ns:
        s3_client = get_s3_client()
        metrics_key = _ns_key(ns, f"metrics/{batch_id}_metrics.json")
        s3_client.put_object(
            Bucket=MINIO_BUCKET,
            Key=metrics_key,
            Body=json.dumps(metrics, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
        metrics["metrics_s3_key"] = metrics_key

    logger.info("================ PIPELINE METRICS ================")
    for k, v in metrics.items():
        if k != "spark_steps":
            logger.info("  %s: %s", k, v)
    logger.info("==================================================")

    return metrics


def reject_invalid_data(**context) -> Dict[str, Any]:
    """Invalid Branch Step 1: Quarantine invalid data and log rejection details."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    batch_id = val_meta.get("batch_id", "BATCH-UNKNOWN")
    quarantine_path = val_meta.get("quarantine_path")
    error_rate = val_meta.get("error_rate_percent", 0.0)
    ns = init_meta.get("output_namespace")

    logger.warning(
        "PIPELINE REJECTION: Batch %s rejected due to contract violations (error_rate=%.2f%%, quarantine=%s)",
        batch_id,
        error_rate,
        quarantine_path,
    )

    rejection_payload = {
        "batch_id": batch_id,
        "experiment_id": init_meta.get("experiment_id"),
        "group_id": init_meta.get("group_id"),
        "scenario_id": init_meta.get("scenario_id"),
        "output_namespace": ns,
        "branch_decision": "INVALID",
        "action": "QUARANTINE_REJECTION",
        "total_input_records": val_meta.get("total_records", 0),
        "valid_records": val_meta.get("valid_records", 0),
        "quarantined_records": val_meta.get("quarantined_records", 0),
        "error_rate_percent": error_rate,
        "valid_s3_key": val_meta.get("valid_key"),
        "quarantine_s3_key": val_meta.get("quarantine_key"),
        "quarantine_path": quarantine_path,
        "status": "REJECTED",
        "pipeline_result": "REJECTED",
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }

    if ns:
        s3_client = get_s3_client()
        metrics_key = _ns_key(ns, f"metrics/{batch_id}_metrics.json")
        s3_client.put_object(
            Bucket=MINIO_BUCKET,
            Key=metrics_key,
            Body=json.dumps(rejection_payload, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
        rejection_payload["metrics_s3_key"] = metrics_key

    return rejection_payload


def send_validation_webhook_alert(**context) -> Dict[str, Any]:
    """Invalid Branch Step 2: Send structured HTTP notification to Webhook Receiver."""
    ti = context["ti"]
    init_meta = ti.xcom_pull(task_ids="init_pipeline_run") or {}
    val_meta = ti.xcom_pull(task_ids="validate_data_contract") or {}
    batch_id = val_meta.get("batch_id", "BATCH-UNKNOWN")
    error_rate = val_meta.get("error_rate_percent", 0.0)
    quarantine_path = val_meta.get("quarantine_path", "N/A")
    ns = init_meta.get("output_namespace")

    alert_payload = {
        "alert_id": f"ALT-VAL-{batch_id[:20]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": "CRITICAL",
        "dag_id": context["dag"].dag_id,
        "task_id": "validate_data_contract",
        "execution_date": str(context.get("logical_date") or datetime.now(timezone.utc).isoformat()),
        "error_message": f"Data contract validation threshold violated: error rate {error_rate}% (quarantine={quarantine_path})",
        "log_url": f"http://localhost:8080/dags/{context['dag'].dag_id}/grid",
    }

    delivered = False
    http_status = None
    try:
        resp = requests.post(
            WEBHOOK_RECEIVER_URL,
            json=alert_payload,
            headers={"Content-Type": "application/json"},
            timeout=5,
        )
        http_status = resp.status_code
        delivered = (200 <= resp.status_code < 300)
        logger.info("Validation alert delivered to Webhook Receiver: HTTP %d", resp.status_code)
    except Exception as exc:
        logger.error("Failed to deliver validation alert to Webhook Receiver: %s", exc)

    result_obj = {"alert_delivered": delivered, "http_status": http_status, "alert_id": alert_payload["alert_id"]}
    if ns:
        try:
            s3_client = get_s3_client()
            s3_client.put_object(
                Bucket=MINIO_BUCKET,
                Key=_ns_key(ns, f"metrics/{batch_id}_alert.json"),
                Body=json.dumps({**result_obj, "payload": alert_payload}, indent=2).encode("utf-8"),
                ContentType="application/json",
            )
        except Exception as exc:
            logger.warning("Could not persist alert evidence to MinIO: %s", exc)
    return result_obj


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
