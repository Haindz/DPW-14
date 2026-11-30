"""
Integration and Verification Tests for PySpark Delta Lake Jobs (Phase 2.4)
Verifies:
  - Job scripts compilation and CLI interfaces (--help)
  - Bronze Delta table structure, canonical + audit schema, and raw history in MinIO
  - Silver Delta table structure, type casting, partition folders, and deduplication
  - FAILED transaction handling (preserved in Bronze, excluded from Silver)
  - Upsert / MERGE behavior (EXP03 updated to SUCCESS, EXP04 older version ignored)
  - Batch ingestion idempotency (duplicate batch skipped)
  - Delta Lake ACID transactions and Time Travel (reading version 0 vs 1)
"""

import json
import os
import subprocess
import pytest
import requests
import boto3

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
MINIO_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123")
BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME", "campusflow")


@pytest.fixture(scope="module")
def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        region_name="us-east-1",
    )


def test_01_job_scripts_compilation_and_cli():
    """Verify PySpark job scripts compile and CLI argument parsers respond."""
    jobs = [
        "spark/jobs/ingest_to_bronze.py",
        "spark/jobs/transform_to_silver.py",
        "spark/jobs/verify_delta_tables.py",
    ]
    for job in jobs:
        res = subprocess.run(
            ["python", "-m", "py_compile", job],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"Compilation failed for {job}: {res.stderr}"

    # Verify CLI help in spark-master
    cli_test_1 = subprocess.run(
        ["docker", "exec", "spark-master", "python3", "/opt/spark/jobs/ingest_to_bronze.py", "--help"],
        capture_output=True,
        text=True,
    )
    assert cli_test_1.returncode == 0
    assert "--batch-id" in cli_test_1.stdout
    assert "--input-format" in cli_test_1.stdout

    cli_test_2 = subprocess.run(
        ["docker", "exec", "spark-master", "python3", "/opt/spark/jobs/transform_to_silver.py", "--help"],
        capture_output=True,
        text=True,
    )
    assert cli_test_2.returncode == 0
    assert "--bronze-path" in cli_test_2.stdout
    assert "--silver-path" in cli_test_2.stdout


def test_02_bronze_delta_table_in_minio(s3_client):
    """Verify Bronze Delta table layout, parquet files, and commit logs in MinIO."""
    resp = s3_client.list_objects_v2(
        Bucket=BUCKET_NAME,
        Prefix="delta/bronze_canteen_transactions/",
    )
    keys = [item["Key"] for item in resp.get("Contents", [])]
    assert len(keys) > 0, "No objects found in Bronze table"

    # Verify _delta_log commits exist
    log_commits = [k for k in keys if "_delta_log/" in k and k.endswith(".json")]
    assert len(log_commits) >= 2, f"Expected at least 2 commit logs in Bronze, found: {log_commits}"
    assert "delta/bronze_canteen_transactions/_delta_log/00000000000000000000.json" in log_commits
    assert "delta/bronze_canteen_transactions/_delta_log/00000000000000000001.json" in log_commits

    # Verify parquet data files exist
    parquet_files = [k for k in keys if k.endswith(".parquet")]
    assert len(parquet_files) >= 2, f"Expected at least 2 parquet parts in Bronze, found: {len(parquet_files)}"


def test_03_silver_delta_table_in_minio(s3_client):
    """Verify Silver Delta table layout, partitioning folder, and commit logs in MinIO."""
    resp = s3_client.list_objects_v2(
        Bucket=BUCKET_NAME,
        Prefix="delta/silver_canteen_transactions/",
    )
    keys = [item["Key"] for item in resp.get("Contents", [])]
    assert len(keys) > 0, "No objects found in Silver table"

    # Verify _delta_log commits exist
    log_commits = [k for k in keys if "_delta_log/" in k and k.endswith(".json")]
    assert len(log_commits) >= 2, f"Expected at least 2 commit logs in Silver, found: {log_commits}"
    assert "delta/silver_canteen_transactions/_delta_log/00000000000000000000.json" in log_commits
    assert "delta/silver_canteen_transactions/_delta_log/00000000000000000001.json" in log_commits

    # Verify partition folder transaction_date=2026-11-21 exists
    partition_files = [k for k in keys if "transaction_date=2026-11-21/" in k and k.endswith(".parquet")]
    assert len(partition_files) > 0, "No parquet files found under transaction_date=2026-11-21 partition"


def test_04_spark_verification_runner():
    """Execute verify_delta_tables.py via spark-submit and assert all criteria pass."""
    cmd = [
        "docker", "exec", "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", "spark://spark-master:7077",
        "--deploy-mode", "client",
        "/opt/spark/jobs/verify_delta_tables.py"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    assert res.returncode == 0, f"Verification failed:\nstderr:\n{res.stderr}\nstdout:\n{res.stdout}"
    assert "ALL DELTA LAKE ACCEPTANCE CRITERIA VERIFIED (PASS)" in res.stdout
    assert "Bronze Total Records  :" in res.stdout
    assert "FAILED Payment Status in Bronze:" in res.stdout
    assert "FAILED Payment Status in Silver: 0" in res.stdout
    assert "Distinct transaction_ids:" in res.stdout
    assert "TXN-20261121-EXP03 Current Silver Status: SUCCESS" in res.stdout
    assert "Time Travel correctly retrieved historical (PENDING) and updated (SUCCESS) versions." in res.stdout


def test_05_bronze_idempotency_retry():
    """Verify that re-ingesting an already committed batch is detected and skipped."""
    cmd = [
        "docker", "exec", "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", "spark://spark-master:7077",
        "--deploy-mode", "client",
        "/opt/spark/jobs/ingest_to_bronze.py",
        "--input", "/opt/spark/data/test/phase_2_4/batch_2.json",
        "--batch-id", "BATCH-EXP-002",
        "--input-format", "json",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    assert res.returncode == 0, f"Idempotency retry failed: {res.stderr}\n{res.stdout}"
    assert "IDEMPOTENCY TRIGGERED" in res.stdout
    assert "Skipping duplicate append to guarantee idempotent ingestion" in res.stdout
