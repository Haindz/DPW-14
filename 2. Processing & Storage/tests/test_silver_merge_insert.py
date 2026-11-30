"""
Unit and Integration Tests for Phase 2.4.1 — Silver MERGE INSERT & Data Safety Verification

Verifies:
- MERGE INSERT path (whenNotMatchedInsert) adds new records into an existing Silver Delta table
- Repeated Silver transformation idempotency (numTargetRowsInserted == 0 on repeat)
- MERGE UPDATE behavior (existing records updated when timestamp is newer)
- Older records ignored (not overwriting newer Silver state)
- Canonical Delta Lake Bronze and Silver tables remain intact and unmodified
"""

import json
import os
import subprocess
import pytest
import boto3

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
MINIO_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123")
BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME", "campusflow")

TEST_PREFIX_SILVER = "delta/_verification/phase_2_4_1/silver/"
TEST_PREFIX_BRONZE = "delta/_verification/phase_2_4_1/bronze/"
CANONICAL_PREFIX_BRONZE = "delta/bronze_canteen_transactions/"
CANONICAL_PREFIX_SILVER = "delta/silver_canteen_transactions/"


@pytest.fixture(scope="module")
def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        region_name="us-east-1",
    )


def test_01_verify_spark_phase_2_4_1_runner():
    """Execute verify_phase_2_4_1.py inside spark-master container."""
    cmd = [
        "docker", "exec", "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", "spark://spark-master:7077",
        "--deploy-mode", "client",
        "/opt/spark/jobs/verify_phase_2_4_1.py"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, f"Verification failed:\nstderr:\n{res.stderr}\nstdout:\n{res.stdout}"
    assert "ALL PHASE 2.4.1 VERIFICATION CHECKS PASSED (PASS)" in res.stdout
    assert "Test Bronze Row Count: 3" in res.stdout
    assert "Test Silver Total Records : 3" in res.stdout
    assert "PROVEN: Version 1 inserted exactly 1 new record via whenNotMatchedInsert() during MERGE!" in res.stdout
    assert "PROVEN: Version 2 inserted 0 new records during re-run (idempotency preserved)!" in res.stdout
    assert "Canonical Bronze Row Count: 8" in res.stdout
    assert "Canonical Silver Row Count: 5" in res.stdout


def test_02_silver_merge_insert_commit_metrics(s3_client):
    """Inspect Delta commit log for Version 1 in MinIO to confirm MERGE INSERT metrics."""
    commit_key_v1 = f"{TEST_PREFIX_SILVER}_delta_log/00000000000000000001.json"
    obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=commit_key_v1)
    lines = obj["Body"].read().decode("utf-8").strip().split("\n")
    
    commit_info = None
    for line in lines:
        entry = json.loads(line)
        if "commitInfo" in entry:
            commit_info = entry["commitInfo"]
            break

    assert commit_info is not None, "Missing commitInfo in v1 commit log"
    assert commit_info["operation"] == "MERGE", f"Expected MERGE operation, got {commit_info['operation']}"
    
    metrics = commit_info.get("operationMetrics", {})
    assert metrics.get("numTargetRowsInserted") == "1", f"Expected numTargetRowsInserted == 1, got {metrics.get('numTargetRowsInserted')}"
    assert metrics.get("numOutputRows") == "3", f"Expected numOutputRows == 3, got {metrics.get('numOutputRows')}"
    assert "whenNotMatchedInsert" in str(commit_info) or "insert" in commit_info.get("operationParameters", {}).get("notMatchedPredicates", "")


def test_03_silver_idempotency_commit_metrics(s3_client):
    """Inspect Delta commit log for Version 2 in MinIO to confirm 0 new inserts on rerun."""
    commit_key_v2 = f"{TEST_PREFIX_SILVER}_delta_log/00000000000000000002.json"
    obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=commit_key_v2)
    lines = obj["Body"].read().decode("utf-8").strip().split("\n")
    
    commit_info = None
    for line in lines:
        entry = json.loads(line)
        if "commitInfo" in entry:
            commit_info = entry["commitInfo"]
            break

    assert commit_info is not None, "Missing commitInfo in v2 commit log"
    assert commit_info["operation"] == "MERGE"
    
    metrics = commit_info.get("operationMetrics", {})
    assert metrics.get("numTargetRowsInserted") == "0", f"Expected numTargetRowsInserted == 0, got {metrics.get('numTargetRowsInserted')}"
    assert metrics.get("numOutputRows") == "3", f"Expected numOutputRows == 3, got {metrics.get('numOutputRows')}"


def test_04_canonical_tables_integrity(s3_client):
    """Audit canonical Bronze and Silver tables in MinIO to verify zero unintended modification."""
    # Canonical Bronze check
    resp_bronze = s3_client.list_objects_v2(Bucket=BUCKET_NAME, Prefix=CANONICAL_PREFIX_BRONZE)
    bronze_keys = [item["Key"] for item in resp_bronze.get("Contents", [])]
    bronze_commits = [k for k in bronze_keys if "_delta_log/" in k and k.endswith(".json")]
    assert len(bronze_commits) == 2, f"Expected exactly 2 commits in Canonical Bronze, found {len(bronze_commits)}"

    # Canonical Silver check
    resp_silver = s3_client.list_objects_v2(Bucket=BUCKET_NAME, Prefix=CANONICAL_PREFIX_SILVER)
    silver_keys = [item["Key"] for item in resp_silver.get("Contents", [])]
    silver_commits = [k for k in silver_keys if "_delta_log/" in k and k.endswith(".json")]
    assert len(silver_commits) == 2, f"Expected exactly 2 commits in Canonical Silver, found {len(silver_commits)}"


def test_05_silver_merge_update_regression(s3_client):
    """Verify canonical Silver table maintains Phase 2.4 rules: update on newer, older ignored, FAILED filtered."""
    silver_v1_commit = f"{CANONICAL_PREFIX_SILVER}_delta_log/00000000000000000001.json"
    obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=silver_v1_commit)
    lines = obj["Body"].read().decode("utf-8").strip().split("\n")
    
    commit_info = None
    for line in lines:
        entry = json.loads(line)
        if "commitInfo" in entry:
            commit_info = entry["commitInfo"]
            break

    assert commit_info is not None
    assert commit_info["operation"] == "MERGE"
    
    # Verify matched update predicate is present
    op_params = commit_info.get("operationParameters", {})
    assert "update" in op_params.get("matchedPredicates", "")

    # Execute verify_delta_tables.py to assert canonical Silver data integrity
    cmd = [
        "docker", "exec", "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", "spark://spark-master:7077",
        "--deploy-mode", "client",
        "/opt/spark/jobs/verify_delta_tables.py"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, f"Canonical regression check failed: {res.stderr}\n{res.stdout}"
    assert "TXN-20261121-EXP03 Current Silver Status: SUCCESS" in res.stdout
    assert "FAILED Payment Status in Silver: 0" in res.stdout
    assert "Time Travel correctly retrieved historical (PENDING) and updated (SUCCESS) versions." in res.stdout

