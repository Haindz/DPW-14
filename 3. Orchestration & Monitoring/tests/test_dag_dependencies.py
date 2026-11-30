"""Topology and Dependency Graph Tests for CampusFlow Master End-to-End DAG.

Contract & Requirements Reference:
- end-to-end-DAG-flow.puml
- Task 3.4 (Section 5 & 9)
- tests/test_dag_dependencies.py
"""

import json
import subprocess
import pytest


def _run_in_airflow_container(code_str: str) -> str:
    """Helper to execute Python code inside airflow-scheduler container."""
    cmd = ["docker", "exec", "airflow-scheduler", "python3", "-c", code_str]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, f"Command in container failed: {result.stderr}\nOutput: {result.stdout}"
    return result.stdout.strip()


def test_init_pipeline_run_is_root():
    """Verify Stage 1 init_pipeline_run is root with no upstreams."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
t = dag.get_task('init_pipeline_run')
print(json.dumps([u.task_id for u in t.upstream_list]))
"""
    output = _run_in_airflow_container(code)
    upstreams = json.loads(output)
    assert upstreams == [], f"Expected init_pipeline_run to have 0 upstreams, got {upstreams}"


def test_parallel_ingestion_topology():
    """Verify Stage 2 batch and stream ingestion are parallel children of init_pipeline_run."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
t_init = dag.get_task('init_pipeline_run')
t_batch = dag.get_task('extract_batch_sources')
t_stream = dag.get_task('consume_streaming_events')

downstreams = [d.task_id for d in t_init.downstream_list]
batch_down = [d.task_id for d in t_batch.downstream_list]
stream_down = [d.task_id for d in t_stream.downstream_list]

print(json.dumps({
    'init_downstreams': downstreams,
    'batch_downstreams': batch_down,
    'stream_downstreams': stream_down,
    'batch_in_stream_up': 'extract_batch_sources' in [u.task_id for u in t_stream.upstream_list],
    'stream_in_batch_up': 'consume_streaming_events' in [u.task_id for u in t_batch.upstream_list],
}))
"""
    output = _run_in_airflow_container(code)
    data = json.loads(output)

    assert "extract_batch_sources" in data["init_downstreams"]
    assert "consume_streaming_events" in data["init_downstreams"]
    # Neither ingestion task is upstream of the other (strictly parallel)
    assert not data["batch_in_stream_up"]
    assert not data["stream_in_batch_up"]


def test_ingestion_converges_at_validation():
    """Verify Stage 3 validate_data_contract joins both parallel ingestion tasks."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
t_val = dag.get_task('validate_data_contract')
print(json.dumps([u.task_id for u in t_val.upstream_list]))
"""
    output = _run_in_airflow_container(code)
    upstreams = set(json.loads(output))
    assert upstreams == {"extract_batch_sources", "consume_streaming_events"}


def test_branching_decision_fanout():
    """Verify Stage 4 branch_validation_decision forks into exactly 2 downstream targets."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
t_branch = dag.get_task('branch_validation_decision')
val_down = [d.task_id for d in dag.get_task('validate_data_contract').downstream_list]
branch_down = [d.task_id for d in t_branch.downstream_list]
print(json.dumps({'val_down': val_down, 'branch_down': branch_down}))
"""
    output = _run_in_airflow_container(code)
    data = json.loads(output)

    assert data["val_down"] == ["branch_validation_decision"]
    assert set(data["branch_down"]) == {"stage_and_write_raw_data", "reject_invalid_data"}


def test_valid_processing_path_flow():
    """Verify complete linear sequence of Valid processing path ending in pipeline_success."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag

chain = [
    'stage_and_write_raw_data',
    'run_spark_transformations',
    'execute_dbt_models',
    'run_data_quality_checks',
    'publish_pipeline_metrics',
    'pipeline_success',
]

links = {}
for i in range(len(chain) - 1):
    curr_t = dag.get_task(chain[i])
    next_id = chain[i + 1]
    is_down = next_id in [d.task_id for d in curr_t.downstream_list]
    links[f"{chain[i]} -> {next_id}"] = is_down

success_t = dag.get_task('pipeline_success')
links['success_has_no_downstream'] = (len(success_t.downstream_list) == 0)

print(json.dumps(links))
"""
    output = _run_in_airflow_container(code)
    links = json.loads(output)

    for step, is_connected in links.items():
        assert is_connected is True, f"Failed dependency link: {step}"


def test_invalid_path_execution_flow():
    """Verify linear sequence of Invalid quarantine/alert path ending in send_validation_webhook_alert."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag
t_reject = dag.get_task('reject_invalid_data')
t_alert = dag.get_task('send_validation_webhook_alert')

print(json.dumps({
    'reject_to_alert': 'send_validation_webhook_alert' in [d.task_id for d in t_reject.downstream_list],
    'alert_terminal': len(t_alert.downstream_list) == 0,
}))
"""
    output = _run_in_airflow_container(code)
    data = json.loads(output)

    assert data["reject_to_alert"] is True
    assert data["alert_terminal"] is True


def test_no_cross_branch_contamination():
    """Verify no unexpected cross-branch dependencies exist between valid and invalid flows."""
    code = """
import json
from dags.campusflow_canteen_e2e_dag import dag

valid_tasks = [
    'stage_and_write_raw_data',
    'run_spark_transformations',
    'execute_dbt_models',
    'run_data_quality_checks',
    'publish_pipeline_metrics',
    'pipeline_success',
]

invalid_tasks = [
    'reject_invalid_data',
    'send_validation_webhook_alert',
]

violations = []
for v in valid_tasks:
    vt = dag.get_task(v)
    for inv in invalid_tasks:
        if inv in [u.task_id for u in vt.upstream_list]:
            violations.append(f"{inv} is upstream of valid task {v}")

for inv in invalid_tasks:
    it = dag.get_task(inv)
    for v in valid_tasks:
        if v in [u.task_id for u in it.upstream_list] and v != 'branch_validation_decision':
            violations.append(f"{v} is upstream of invalid task {inv}")

print(json.dumps(violations))
"""
    output = _run_in_airflow_container(code)
    violations = json.loads(output)
    assert violations == [], f"Detected cross-branch dependency violations: {violations}"
