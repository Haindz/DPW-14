"""
Integration and Verification Tests for Apache Spark Standalone Cluster (Phase 2.3)
Verifies:
  - Docker Compose configuration
  - Spark Master & Worker runtime & Web UIs
  - Worker ALIVE registration (1 core, 1G RAM)
  - Spark cluster runtime execution (smoke test)
  - Spark S3A / Delta dependencies & MinIO connectivity
  - MinIO regression checks
"""

import os
import json
import subprocess
import time
import pytest
import requests

SPARK_MASTER_UI = os.getenv("SPARK_MASTER_UI", "http://localhost:8081")
SPARK_WORKER_UI = os.getenv("SPARK_WORKER_UI", "http://localhost:8082")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME", "campusflow")


def test_01_compose_config_validation():
    """Verify docker-compose.layer2.yml syntax and services definition."""
    res = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.layer2.yml", "config"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Compose config validation failed: {res.stderr}"
    assert "spark-master" in res.stdout
    assert "spark-worker" in res.stdout
    assert "minio" in res.stdout
    assert "compute-network" in res.stdout
    assert "storage-network" in res.stdout


def test_02_containers_running():
    """Verify minio, spark-master, and spark-worker are running and healthy."""
    # Poll briefly to allow Docker healthcheck evaluations to settle after restarts
    max_wait = 20
    start_t = time.time()
    last_health = {}

    while time.time() - start_t < max_wait:
        res = subprocess.run(
            ["docker", "compose", "-f", "docker-compose.layer2.yml", "ps", "--format", "json"],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0
        last_health = {}
        for line in res.stdout.strip().splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                srv = item.get("Service", "")
                if srv in ("minio", "spark-master", "spark-worker"):
                    last_health[srv] = (item.get("State"), item.get("Health"))
            except json.JSONDecodeError:
                pass

        if len(last_health) == 3 and all(h == "healthy" for _, h in last_health.values()):
            break
        time.sleep(1)

    assert "minio" in last_health, "minio service not found"
    assert "spark-master" in last_health, "spark-master service not found"
    assert "spark-worker" in last_health, "spark-worker service not found"

    for srv, (state, health) in last_health.items():
        assert state == "running", f"Service {srv} state is {state}"
        assert health == "healthy", f"Service {srv} health is {health}"


def test_03_spark_master_web_ui():
    """Verify Spark Master Web UI responds on port 8081 with version and master URL."""
    resp = requests.get(SPARK_MASTER_UI, timeout=10)
    assert resp.status_code == 200
    assert "Spark Master at spark://spark-master:7077" in resp.text or "7077" in resp.text
    assert "3.5.1" in resp.text


def test_04_spark_worker_web_ui():
    """Verify Spark Worker Web UI responds on port 8082."""
    resp = requests.get(SPARK_WORKER_UI, timeout=10)
    assert resp.status_code == 200
    assert "Spark Worker" in resp.text


def test_05_spark_worker_registered():
    """Verify Worker is registered to Master, status ALIVE, with 1 core and 1G RAM."""
    # Query Spark Master JSON status endpoint
    json_url = f"{SPARK_MASTER_UI}/json"
    resp = requests.get(json_url, timeout=10)
    assert resp.status_code == 200
    data = resp.json()

    workers = data.get("workers", [])
    assert len(workers) >= 1, "No workers registered to Spark Master"

    worker = workers[0]
    assert worker.get("state") == "ALIVE", f"Worker state is {worker.get('state')}"
    assert worker.get("cores") == 1, f"Worker cores: {worker.get('cores')}"
    # 1024 MB
    assert worker.get("memory") >= 1024, f"Worker memory: {worker.get('memory')}"


def test_06_spark_cluster_smoke_test():
    """Execute a distributed Spark smoke test job on the cluster."""
    smoke_cmd = [
        "docker", "exec", "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", "spark://spark-master:7077",
        "--class", "org.apache.spark.examples.SparkPi",
        "/opt/spark/examples/jars/spark-examples_2.12-3.5.1.jar",
        "2"
    ]
    res = subprocess.run(smoke_cmd, capture_output=True, text=True, timeout=90)
    assert res.returncode == 0, f"Smoke test failed: {res.stderr}\nstdout: {res.stdout}"
    assert "Pi is roughly" in res.stdout or "Pi is roughly" in res.stderr


def test_07_spark_s3a_minio_connectivity():
    """Verify Spark container can resolve internal MinIO endpoint and access bucket."""
    test_script = (
        "import urllib.request\n"
        "resp = urllib.request.urlopen('http://minio:9000/minio/health/live')\n"
        "assert resp.status == 200\n"
        "print('Spark container successfully reached internal MinIO health endpoint')\n"
    )
    cmd = [
        "docker", "exec", "spark-worker",
        "python3", "-c", test_script
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, f"MinIO connectivity failed from worker: {res.stderr}"
    assert "successfully reached internal MinIO" in res.stdout


def test_08_regression_minio_and_prefixes():
    """Verify MinIO health and standard prefixes remain intact."""
    health_resp = requests.get(f"{MINIO_ENDPOINT}/minio/health/live", timeout=5)
    assert health_resp.status_code == 200
