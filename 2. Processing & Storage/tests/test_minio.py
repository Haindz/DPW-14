"""
Unit and Integration Tests for MinIO S3 Object Storage (Phase 2.2)
Tests: Compose, Health, S3 API operations, Idempotency, and Persistence
"""

import os
import subprocess
import sys
import time
import uuid
import boto3
from botocore.client import Config
import pytest
import requests

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
MINIO_CONSOLE_URL = os.getenv("MINIO_CONSOLE_URL", "http://localhost:9001")
MINIO_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123")
MINIO_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME", "campusflow")

STANDARD_PREFIXES = [
    "raw/rest_api/",
    "raw/csv_batch/",
    "raw/kafka_stream/",
    "delta/bronze_canteen_transactions/",
    "delta/silver_canteen_transactions/",
    "quarantine/invalid_transactions/",
]


@pytest.fixture(scope="session")
def s3_client():
    client = boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        region_name=MINIO_REGION,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
    return client


def test_01_compose_config_validation():
    """Verify docker-compose.layer2.yml syntax and schema validity."""
    res = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.layer2.yml", "config"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Compose config failed: {res.stderr}"
    assert "minio" in res.stdout
    assert "campusflow_minio_data" in res.stdout
    assert "storage-network" in res.stdout


def test_02_minio_health_live_endpoint():
    """Verify MinIO healthcheck live endpoint responds HTTP 200."""
    url = f"{MINIO_ENDPOINT}/minio/health/live"
    resp = requests.get(url, timeout=5)
    assert resp.status_code == 200


def test_03_minio_console_accessible():
    """Verify MinIO Web Console is accessible on port 9001."""
    resp = requests.get(MINIO_CONSOLE_URL, timeout=5)
    assert resp.status_code == 200


def test_04_s3_connection_and_bucket_exists(s3_client):
    """Verify connection to MinIO S3 API and presence of campusflow bucket."""
    buckets_resp = s3_client.list_buckets()
    bucket_names = [b["Name"] for b in buckets_resp.get("Buckets", [])]
    assert BUCKET_NAME in bucket_names


def test_05_standard_prefixes_exist(s3_client):
    """Verify all 6 canonical prefixes exist in campusflow bucket."""
    objects = s3_client.list_objects_v2(Bucket=BUCKET_NAME)
    keys = [item["Key"] for item in objects.get("Contents", [])]

    for prefix in STANDARD_PREFIXES:
        expected_marker = f"{prefix.strip('/')}/.gitkeep"
        assert (
            expected_marker in keys
        ), f"Missing prefix marker: {expected_marker} in keys: {keys}"


def test_06_s3_upload_download_verify(s3_client):
    """Verify object upload, read-back assertion, and object cleanup."""
    test_id = str(uuid.uuid4())
    test_key = f"validation-smoke-test/{test_id}.txt"
    test_content = f"CampusFlow S3 verification test payload - ID: {test_id}".encode("utf-8")

    # 1. Upload
    put_resp = s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=test_key,
        Body=test_content,
        ContentType="text/plain",
    )
    assert put_resp["ResponseMetadata"]["HTTPStatusCode"] == 200

    # 2. Download & Verify
    get_resp = s3_client.get_object(Bucket=BUCKET_NAME, Key=test_key)
    downloaded_content = get_resp["Body"].read()
    assert downloaded_content == test_content

    # 3. Cleanup test object only
    del_resp = s3_client.delete_object(Bucket=BUCKET_NAME, Key=test_key)
    assert del_resp["ResponseMetadata"]["HTTPStatusCode"] in (200, 204)

    # 4. Verify deleted
    with pytest.raises(Exception):
        s3_client.head_object(Bucket=BUCKET_NAME, Key=test_key)


def test_07_idempotent_initialization():
    """Verify scripts/init_minio.py runs idempotently without error or data loss."""
    res1 = subprocess.run(
        [sys.executable, "scripts/init_minio.py"],
        capture_output=True,
        text=True,
    )
    assert res1.returncode == 0, f"init_minio run 1 failed: {res1.stderr}"
    assert "PASSED" in res1.stdout or "PASSED" in res1.stderr

    res2 = subprocess.run(
        [sys.executable, "scripts/init_minio.py"],
        capture_output=True,
        text=True,
    )
    assert res2.returncode == 0, f"init_minio run 2 failed: {res2.stderr}"
    assert "already exists" in res2.stdout or "already exists" in res2.stderr


def test_08_persistence_verification(s3_client):
    """Verify data persistence in campusflow_minio_data across container restart."""
    marker_id = str(uuid.uuid4())
    marker_key = f"persistence-test/marker_{marker_id}.txt"
    marker_data = f"Persistent data across restart - {marker_id}".encode("utf-8")

    # 1. Put marker object before restart
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=marker_key,
        Body=marker_data,
        ContentType="text/plain",
    )

    # 2. Restart container via docker compose
    restart_res = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.layer2.yml", "restart", "minio"],
        capture_output=True,
        text=True,
    )
    assert restart_res.returncode == 0, f"Docker compose restart failed: {restart_res.stderr}"

    # 3. Wait for service to be healthy again
    max_wait = 40
    healthy = False
    start_time = time.time()
    while time.time() - start_time < max_wait:
        try:
            resp = requests.get(f"{MINIO_ENDPOINT}/minio/health/live", timeout=2)
            if resp.status_code == 200:
                healthy = True
                break
        except Exception:
            pass
        time.sleep(1)

    assert healthy, "MinIO failed to recover to healthy state after restart"

    # 4. Verify bucket and marker object still exist after restart
    obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=marker_key)
    persisted_content = obj["Body"].read()
    assert persisted_content == marker_data, "Persisted content did not match original data"

    # 5. Clean up marker object only
    s3_client.delete_object(Bucket=BUCKET_NAME, Key=marker_key)
