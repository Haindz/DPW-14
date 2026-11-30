"""Unit and Integrity Tests for CampusFlow Master End-to-End DAG.

Contract & Requirements Reference:
- Task 3.4 (Section 9: Testing Requirements)
- 04-LAYER-3-ORCHESTRATION-AND-MONITORING.md
- tests/test_dag_integrity.py
"""

from datetime import timedelta
import json
import subprocess
import sys
import pytest

EXPECTED_DAG_ID = "campusflow_canteen_e2e_dag"

EXPECTED_TASK_IDS = {
    "init_pipeline_run",
    "extract_batch_sources",
    "consume_streaming_events",
    "validate_data_contract",
    "branch_validation_decision",
    "stage_and_write_raw_data",
    "run_spark_transformations",
    "execute_dbt_models",
    "run_data_quality_checks",
    "publish_pipeline_metrics",
    "pipeline_success",
    "reject_invalid_data",
    "send_validation_webhook_alert",
}


def _run_in_airflow_container(code_str: str) -> str:
    """Helper to execute Python code inside airflow-scheduler container."""
    cmd = ["docker", "exec", "airflow-scheduler", "python3", "-c", code_str]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, f"Command in container failed: {result.stderr}\nOutput: {result.stdout}"
    return result.stdout.strip()


def test_dag_import_in_airflow():
    """Verify DAG can be cleanly imported in Airflow 3.4.0 environment without error."""
    code = """
import sys
sys.path.insert(0, '/opt/airflow')
from dags.campusflow_canteen_e2e_dag import dag
assert dag is not None
print(dag.dag_id)
"""
    output = _run_in_airflow_container(code)
    assert output == EXPECTED_DAG_ID


def test_dag_id_matches_contract():
    """Verify DAG ID exactly matches canonical name campusflow_canteen_e2e_dag."""
    code = """
from dags.campusflow_canteen_e2e_dag import dag
print(dag.dag_id)
"""
    output = _run_in_airflow_container(code)
    assert output == EXPECTED_DAG_ID


def test_zero_dag_import_errors():
    """Verify Airflow reports zero import errors for the DAG."""
    cmd = ["docker", "exec", "airflow-scheduler", "airflow", "dags", "list-import-errors"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0
    assert "No data found" in result.stdout or result.stdout.strip() == ""


def test_all_13_task_ids_present():
    """Verify all 13 canonical task IDs exist in DAG."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
print(json.dumps([t.task_id for t in dag.tasks]))
"""
    output = _run_in_airflow_container(code)
    tasks = set(json.loads(output))
    assert tasks == EXPECTED_TASK_IDS, f"Missing: {EXPECTED_TASK_IDS - tasks}, Unexpected: {tasks - EXPECTED_TASK_IDS}"


def test_failure_callback_attached():
    """Verify on_failure_callback is attached to DAG default_args."""
    code = """
from dags.campusflow_canteen_e2e_dag import dag
cb = dag.default_args.get('on_failure_callback')
assert cb is not None, 'on_failure_callback is missing from default_args'
assert callable(cb), 'on_failure_callback must be callable'
print(cb.__name__)
"""
    output = _run_in_airflow_container(code)
    assert "send_failure_alert" in output


def test_task_timeouts_and_retries_compliance():
    """Verify execution timeouts and retry configurations adhere to Layer 3 contract."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag

task_map = {t.task_id: t for t in dag.tasks}

checks = {
    'extract_batch_sources': {
        'retries': task_map['extract_batch_sources'].retries,
        'retry_delay_seconds': task_map['extract_batch_sources'].retry_delay.total_seconds() if task_map['extract_batch_sources'].retry_delay else None,
        'timeout_seconds': task_map['extract_batch_sources'].execution_timeout.total_seconds() if task_map['extract_batch_sources'].execution_timeout else None,
    },
    'consume_streaming_events': {
        'retries': task_map['consume_streaming_events'].retries,
        'retry_delay_seconds': task_map['consume_streaming_events'].retry_delay.total_seconds() if task_map['consume_streaming_events'].retry_delay else None,
        'timeout_seconds': task_map['consume_streaming_events'].execution_timeout.total_seconds() if task_map['consume_streaming_events'].execution_timeout else None,
    },
    'run_spark_transformations': {
        'retries': task_map['run_spark_transformations'].retries,
        'retry_delay_seconds': task_map['run_spark_transformations'].retry_delay.total_seconds() if task_map['run_spark_transformations'].retry_delay else None,
        'timeout_seconds': task_map['run_spark_transformations'].execution_timeout.total_seconds() if task_map['run_spark_transformations'].execution_timeout else None,
    },
    'execute_dbt_models': {
        'retries': task_map['execute_dbt_models'].retries,
        'retry_delay_seconds': task_map['execute_dbt_models'].retry_delay.total_seconds() if task_map['execute_dbt_models'].retry_delay else None,
        'timeout_seconds': task_map['execute_dbt_models'].execution_timeout.total_seconds() if task_map['execute_dbt_models'].execution_timeout else None,
    },
}
print(json.dumps(checks))
"""
    output = _run_in_airflow_container(code)
    checks = json.loads(output)

    # Ingestion contract: retries=2, retry_delay=20s, timeout=180s (3m)
    assert checks["extract_batch_sources"]["retries"] == 2
    assert checks["extract_batch_sources"]["retry_delay_seconds"] == 20.0
    assert checks["extract_batch_sources"]["timeout_seconds"] == 180.0

    assert checks["consume_streaming_events"]["retries"] == 2
    assert checks["consume_streaming_events"]["retry_delay_seconds"] == 20.0
    assert checks["consume_streaming_events"]["timeout_seconds"] == 180.0

    # Spark & dbt contract: retries=1, retry_delay=30s, timeout=600s (10m)
    assert checks["run_spark_transformations"]["retries"] == 1
    assert checks["run_spark_transformations"]["retry_delay_seconds"] == 30.0
    assert checks["run_spark_transformations"]["timeout_seconds"] == 600.0

    assert checks["execute_dbt_models"]["retries"] == 1
    assert checks["execute_dbt_models"]["retry_delay_seconds"] == 30.0
    assert checks["execute_dbt_models"]["timeout_seconds"] == 600.0
