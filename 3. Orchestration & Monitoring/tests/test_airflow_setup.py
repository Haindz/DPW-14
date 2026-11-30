"""Unit and Integration Tests for Phase 3.1: Airflow 3.4.0 Multi-Service Setup."""

import json
import subprocess
import pytest
import requests


def test_compose_config_valid():
    """AC-01: Docker Compose configuration valid."""
    cmd = ["docker", "compose", "-f", "docker-compose.layer3.yml", "config"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, f"docker compose config failed: {result.stderr}"


def test_four_services_defined_and_running():
    """AC-02 & AC-03: Four services defined, running, with pinned image 3.4.0."""
    services = [
        "airflow-api-server",
        "airflow-scheduler",
        "airflow-dag-processor",
        "airflow-triggerer",
    ]
    for svc in services:
        inspect_cmd = ["docker", "inspect", svc]
        res = subprocess.run(inspect_cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"Service {svc} is not running: {res.stderr}"
        data = json.loads(res.stdout)[0]
        # Verify status is running
        assert data["State"]["Running"] is True, f"Service {svc} is not running"
        # Verify image is pinned
        image_name = data["Config"]["Image"]
        assert "3.4.0" in image_name, f"Service {svc} image is not 3.4.0: {image_name}"


def test_local_executor_active():
    """AC-04: LocalExecutor is configured and active."""
    inspect_cmd = ["docker", "inspect", "airflow-scheduler"]
    res = subprocess.run(inspect_cmd, capture_output=True, text=True)
    assert res.returncode == 0
    data = json.loads(res.stdout)[0]
    envs = dict(e.split("=", 1) for e in data["Config"]["Env"] if "=" in e)
    assert envs.get("AIRFLOW__CORE__EXECUTOR") == "LocalExecutor"


def test_shared_postgres_connected():
    """AC-05 & AC-06: Shared PostgreSQL connected and migrated."""
    cmd = [
        "docker", "exec", "postgres",
        "psql", "-U", "airflow_user", "-d", "airflow_db",
        "-c", "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"Failed to query airflow_db: {res.stderr}"
    lines = [line.strip() for line in res.stdout.splitlines() if line.strip().isdigit()]
    assert len(lines) > 0 and int(lines[0]) >= 50, f"Expected >50 tables in airflow_db, got {lines}"


def test_api_server_health_endpoint():
    """AC-07: Healthcheck endpoint reports all components healthy."""
    url = "http://localhost:8080/api/v2/monitor/health"
    try:
        resp = requests.get(url, timeout=10)
        assert resp.status_code == 200, f"Health endpoint returned status {resp.status_code}"
        data = resp.json()
        assert data["metadatabase"]["status"] == "healthy"
        assert data["scheduler"]["status"] == "healthy"
        assert data["triggerer"]["status"] == "healthy"
        assert data["dag_processor"]["status"] == "healthy"
    except requests.exceptions.RequestException as e:
        pytest.fail(f"Could not connect to Airflow API server: {e}")


def test_ui_accessible_and_auth():
    """AC-11 & AC-12: Web UI reachable and administrator authentication functional."""
    # Check UI landing page
    ui_resp = requests.get("http://localhost:8080/", timeout=10)
    assert ui_resp.status_code == 200

    # Check SimpleAuthManager token creation
    token_url = "http://localhost:8080/auth/token"
    token_resp = requests.post(token_url, json={"username": "admin", "password": "admin"}, timeout=10)
    assert token_resp.status_code == 201, f"Auth failed: {token_resp.text}"
    token_data = token_resp.json()
    assert "access_token" in token_data
    access_token = token_data["access_token"]
    assert len(access_token) > 50

    # Query authenticated API with token
    headers = {"Authorization": f"Bearer {access_token}"}
    dags_resp = requests.get("http://localhost:8080/api/v2/dags", headers=headers, timeout=10)
    assert dags_resp.status_code == 200


def test_jobs_alive():
    """AC-08, AC-09, AC-10: Verify Scheduler, Dag Processor, Triggerer alive jobs."""
    jobs = [
        ("airflow-scheduler", "SchedulerJob"),
        ("airflow-dag-processor", "DagProcessorJob"),
        ("airflow-triggerer", "TriggererJob"),
    ]
    for container, job_type in jobs:
        cmd = ["docker", "exec", container, "airflow", "jobs", "check", "--job-type", job_type, "--local"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"Job check failed for {container} ({job_type}): {res.stderr} {res.stdout}"
        assert "Found one alive job" in res.stdout
