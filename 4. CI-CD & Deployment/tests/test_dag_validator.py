"""Unit Tests for DAG Integrity Validator (scripts/validate_dags.py).

Contract & Specification Reference:
- Layer 4 Contract: 05-LAYER-4-CI-CD-AND-DEPLOYMENT.md
- Layer 3 Contract: 04-LAYER-3-ORCHESTRATION-AND-MONITORING.md
- Topology Reference: end-to-end-DAG-flow.puml
- Task 4.3 & Task 4.3.1 (Contract Alignment & Corrective Validation)
"""

import ast
from pathlib import Path

from scripts.validate_dags import (
    ALL_CRITICAL_EDGES,
    CANONICAL_DAG_ID,
    CRITICAL_DEPENDENCY_PATHS,
    DAGVisitor,
    audit_dag_contract,
    detect_cycles_in_graph,
    find_dag_directory,
    format_reconciliation_matrix,
    validate_dag_file,
)


def test_validator_script_exists():
    """Verify scripts/validate_dags.py exists."""
    p = Path("scripts/validate_dags.py")
    assert p.is_file(), f"Expected script at {p}"


def test_find_dag_directory_locates_valid_dir():
    """Verify find_dag_directory finds the actual DAGs directory containing Python files."""
    dag_dir = find_dag_directory()
    assert dag_dir.exists(), f"DAG directory does not exist: {dag_dir}"
    assert dag_dir.is_dir(), f"DAG path is not a directory: {dag_dir}"
    py_files = list(dag_dir.glob("*.py"))
    assert len(py_files) > 0, f"No python DAG files found in {dag_dir}"


def test_canonical_dag_passes_validation():
    """Verify the real production DAG passes all validation checks with zero errors."""
    dag_dir = find_dag_directory()
    canonical_file = dag_dir / f"{CANONICAL_DAG_ID}.py"
    assert canonical_file.exists(), f"Canonical DAG file missing: {canonical_file}"

    is_valid, errors = validate_dag_file(canonical_file, verbose=False)
    assert is_valid, f"Canonical DAG failed validation: {errors}"
    assert len(errors) == 0


def test_validator_detects_syntax_error(tmp_path: Path):
    """Verify validator catches and flags SyntaxError in invalid Python files."""
    broken_file = tmp_path / "broken_dag.py"
    broken_file.write_text("def broken_func(:\n    pass\n", encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any("SyntaxError" in err for err in errors)


def test_validator_detects_cycle_in_graph():
    """Unit test for detect_cycles_in_graph algorithm with known cyclic topology."""
    # Graph: A -> B -> C -> A (Cycle!)
    nodes = {"task_a", "task_b", "task_c"}
    edges = [
        ("task_a", "task_b"),
        ("task_b", "task_c"),
        ("task_c", "task_a"),
    ]
    cycle = detect_cycles_in_graph(nodes, edges)
    assert cycle is not None, "Cycle should be detected"
    assert set(cycle) == {"task_a", "task_b", "task_c"}


def test_validator_passes_acyclic_graph():
    """Unit test for detect_cycles_in_graph with complex valid diamond DAG topology."""
    # Diamond Graph: Root -> (Left, Right) -> Join -> End
    nodes = {"root", "left", "right", "join", "end"}
    edges = [
        ("root", "left"),
        ("root", "right"),
        ("left", "join"),
        ("right", "join"),
        ("join", "end"),
    ]
    cycle = detect_cycles_in_graph(nodes, edges)
    assert cycle is None, "Graph is acyclic, no cycle should be detected"


def test_validator_detects_cycle_in_dag_file(tmp_path: Path):
    """Functional test: Verify validator flags cycle in a cyclical DAG Python file."""
    cyclic_code = f"""
from datetime import datetime
from airflow import DAG
from airflow.operators.empty import EmptyOperator

with DAG(dag_id="{CANONICAL_DAG_ID}", start_date=datetime(2026, 1, 1)) as dag:
    t1 = EmptyOperator(task_id="init_pipeline_run")
    t2 = EmptyOperator(task_id="extract_batch_sources")
    t3 = EmptyOperator(task_id="consume_streaming_events")

    t1 >> t2 >> t3 >> t1
"""
    cyclic_file = tmp_path / "cyclic_dag.py"
    cyclic_file.write_text(cyclic_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(cyclic_file, verbose=False)
    assert not is_valid
    assert any("CYCLE DEPENDENCY DETECTED" in err for err in errors)


def test_validator_detects_missing_execution_timeout(tmp_path: Path):
    """Functional test: Verify validator detects tasks missing mandatory execution_timeout."""
    code = f"""
from datetime import datetime
from airflow import DAG
from airflow.operators.python import PythonOperator

with DAG(dag_id="{CANONICAL_DAG_ID}", start_date=datetime(2026, 1, 1)) as dag:
    t1 = PythonOperator(task_id="init_pipeline_run", python_callable=lambda: None)
    t2 = PythonOperator(task_id="extract_batch_sources", python_callable=lambda: None)
"""
    file_path = tmp_path / "missing_timeout_dag.py"
    file_path.write_text(code, encoding="utf-8")

    is_valid, errors = validate_dag_file(file_path, verbose=False)
    assert not is_valid
    assert any("missing mandatory 'execution_timeout'" in err for err in errors)


# ==============================================================================
# Task 4.3.1 Corrective Validation & Contract Regression Tests
# ==============================================================================


def test_validator_verifies_all_critical_dependency_paths():
    """Verify that the actual production DAG satisfies all 13 critical dependency edges."""
    dag_dir = find_dag_directory()
    canonical_file = dag_dir / f"{CANONICAL_DAG_ID}.py"
    tree = ast.parse(canonical_file.read_text(encoding="utf-8"))

    visitor = DAGVisitor()
    visitor.visit(tree)

    resolved_edges = [(visitor.var_to_task_id.get(u, u), visitor.var_to_task_id.get(d, d)) for u, d in visitor.edges]
    resolved_edges_set = set(resolved_edges)

    for edge in ALL_CRITICAL_EDGES:
        assert edge in resolved_edges_set, f"Critical edge {edge} missing in canonical DAG"

    assert len(ALL_CRITICAL_EDGES) == 13


def test_validator_detects_missing_operational_task(tmp_path: Path):
    """Regression test: Verify validator fails with exit code 1 if an operational task is missing."""
    # Production DAG content with publish_pipeline_metrics omitted
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    # Replace publish_pipeline_metrics definition
    broken_code = orig_code.replace('task_id="publish_pipeline_metrics"', 'task_id="omitted_metrics"')
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any("Missing canonical operational task IDs" in err for err in errors)
    assert any("publish_pipeline_metrics" in err for err in errors)


def test_validator_detects_missing_ingestion_edge(tmp_path: Path):
    """Regression test: Missing edge in Path 1 (init -> extract) causes validation failure."""
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    # Remove the parallel ingestion fork dependency
    broken_code = orig_code.replace(
        "init_task >> [extract_batch_task, consume_stream_task]",
        "init_task >> consume_stream_task",
    )
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any(
        "Missing critical dependency edge: 'init_pipeline_run' -> 'extract_batch_sources'" in err for err in errors
    )


def test_validator_detects_missing_validation_branch_edge(tmp_path: Path):
    """Regression test: Missing edge in Path 2 (validate -> branch) causes validation failure."""
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    # Remove the branch dependency
    broken_code = orig_code.replace(
        "validate_contract_task >> branch_task",
        "# validate_contract_task >> branch_task",
    )
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any(
        "Missing critical dependency edge: 'validate_data_contract' -> 'branch_validation_decision'" in err
        for err in errors
    )


def test_validator_detects_missing_valid_processing_edge(tmp_path: Path):
    """Regression test: Missing edge in Path 2 (spark -> dbt) causes validation failure."""
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    # Remove spark -> dbt dependency by skipping spark
    broken_code = orig_code.replace(">> spark_transform_task", "")
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any("Missing critical dependency edge" in err for err in errors)


def test_validator_detects_missing_invalid_rejection_edge(tmp_path: Path):
    """Regression test: Missing edge in Path 3 (reject -> webhook) causes validation failure."""
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    broken_code = orig_code.replace(
        "branch_task >> reject_data_task >> alert_webhook_task",
        "branch_task >> reject_data_task",
    )
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any(
        "Missing critical dependency edge: 'reject_invalid_data' -> 'send_validation_webhook_alert'" in err
        for err in errors
    )


def test_validator_contract_reconciliation_matrix():
    """Regression test: Audit function produces complete reconciliation matrix with architectural gap."""
    dag_dir = find_dag_directory()
    canonical_file = dag_dir / f"{CANONICAL_DAG_ID}.py"
    tree = ast.parse(canonical_file.read_text(encoding="utf-8"))

    visitor = DAGVisitor()
    visitor.visit(tree)

    matrix = audit_dag_contract(visitor)
    assert len(matrix) == 17, f"Expected 17 contract elements in matrix, got {len(matrix)}"

    # Verify key contract nodes
    matrix_by_task = {m["contract_task"]: m for m in matrix}

    # Operational tasks and decision nodes should match
    assert matrix_by_task["init_pipeline_run"]["status"] == "MATCH (Operational Task)"
    assert matrix_by_task["[ Data Contract Passed? ]"]["status"] == "MATCH (BranchPythonOperator)"
    assert matrix_by_task["pipeline_success"]["status"] == "MATCH (Terminal EmptyOperator)"

    # Quality failure contract nodes should document architectural gap
    assert "ARCHITECTURAL GAP" in matrix_by_task["record_quality_failure"]["status"]
    assert "ARCHITECTURAL GAP" in matrix_by_task["send_quality_webhook_alert"]["status"]
    assert "send_failure_alert" in matrix_by_task["send_quality_webhook_alert"]["status"]


def test_validator_detects_missing_quality_failure_handling(tmp_path: Path):
    """Regression test: Missing both explicit quality failure tasks and on_failure_callback fails validation."""
    dag_dir = find_dag_directory()
    orig_code = (dag_dir / f"{CANONICAL_DAG_ID}.py").read_text(encoding="utf-8")

    # Strip out on_failure_callback from DEFAULT_ARGS
    broken_code = orig_code.replace('"on_failure_callback": send_failure_alert,', "")
    broken_file = tmp_path / f"{CANONICAL_DAG_ID}.py"
    broken_file.write_text(broken_code, encoding="utf-8")

    is_valid, errors = validate_dag_file(broken_file, verbose=False)
    assert not is_valid
    assert any("Data quality failure path violation" in err for err in errors)


def test_format_reconciliation_matrix_renders_table():
    """Verify format_reconciliation_matrix outputs a structured table."""
    sample_matrix = [
        {
            "contract_task": "test_task",
            "node_type": "Airflow Task",
            "actual_task": "test_task",
            "validator_checks": "Verified",
            "status": "MATCH (Operational Task)",
        }
    ]
    rendered = format_reconciliation_matrix(sample_matrix)
    assert "Contract Task" in rendered
    assert "Node Type" in rendered
    assert "Actual DAG Task" in rendered
    assert "Validator Checks It" in rendered
    assert "Status" in rendered
    assert "test_task" in rendered
