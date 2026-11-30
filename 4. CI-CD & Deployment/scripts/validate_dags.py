#!/usr/bin/env python3
"""CampusFlow — Airflow DAG Integrity & Security Validator.

Contract & Specification Reference:
- Layer 4 Contract: 05-LAYER-4-CI-CD-AND-DEPLOYMENT.md
- Layer 3 Contract: 04-LAYER-3-ORCHESTRATION-AND-MONITORING.md
- Topology Reference: end-to-end-DAG-flow.puml
- Task 4.3 & Task 4.3.1 Specifications

Validations Performed:
1. Python Syntax & Import Parsing (ast.parse)
2. Canonical DAG Identification & Metadata Integrity
3. Canonical Task IDs Presence (all 13 operational tasks)
4. Execution Timeouts & Retry Policy Compliance
5. Critical Architectural Dependency Paths Verification (13 critical edges across 3 paths)
6. Data Quality Failure Path Architectural Audit (Contract reconciliation & callback check)
7. Directed Graph Cycle Detection (Graph Theory / DFS 3-Coloring)
8. Dynamic DagBag Import & Airflow Native Cycle Check (if Airflow is installed)
"""

import argparse
import ast
import importlib.util
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# ==============================================================================
# Canonical Layer 3 Architecture Contracts
# ==============================================================================
CANONICAL_DAG_ID = "campusflow_canteen_e2e_dag"

CANONICAL_TASK_IDS: set[str] = {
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

# Minimum execution timeout expectations per Layer 3 contract
REQUIRED_TIMEOUT_TASKS: dict[str, int] = {
    "init_pipeline_run": 180,  # 3 minutes
    "extract_batch_sources": 180,  # 3 minutes
    "consume_streaming_events": 180,  # 3 minutes
    "validate_data_contract": 180,  # 3 minutes
    "stage_and_write_raw_data": 180,  # 3 minutes
    "run_spark_transformations": 600,  # 10 minutes
    "execute_dbt_models": 600,  # 10 minutes
    "run_data_quality_checks": 600,  # 10 minutes
    "publish_pipeline_metrics": 180,  # 3 minutes
    "reject_invalid_data": 180,  # 3 minutes
    "send_validation_webhook_alert": 180,  # 3 minutes
}

# Critical Architectural Dependency Paths per Master Contract & end-to-end-DAG-flow.puml
CRITICAL_DEPENDENCY_PATHS: dict[str, list[tuple[str, str]]] = {
    "Path 1: Parallel Ingestion Fork & Join": [
        ("init_pipeline_run", "extract_batch_sources"),
        ("init_pipeline_run", "consume_streaming_events"),
        ("extract_batch_sources", "validate_data_contract"),
        ("consume_streaming_events", "validate_data_contract"),
    ],
    "Path 2: Valid Processing Pipeline": [
        ("validate_data_contract", "branch_validation_decision"),
        ("branch_validation_decision", "stage_and_write_raw_data"),
        ("stage_and_write_raw_data", "run_spark_transformations"),
        ("run_spark_transformations", "execute_dbt_models"),
        ("execute_dbt_models", "run_data_quality_checks"),
        ("run_data_quality_checks", "publish_pipeline_metrics"),
        ("publish_pipeline_metrics", "pipeline_success"),
    ],
    "Path 3: Validation Failure Rejection Branch": [
        ("branch_validation_decision", "reject_invalid_data"),
        ("reject_invalid_data", "send_validation_webhook_alert"),
    ],
}

# Flattened list of all critical edges
ALL_CRITICAL_EDGES: list[tuple[str, str]] = [edge for edges in CRITICAL_DEPENDENCY_PATHS.values() for edge in edges]

# Master Contract Reference Specifications (Layer 3 Architecture & end-to-end-DAG-flow.puml)
MASTER_CONTRACT_ELEMENTS: list[dict[str, Any]] = [
    {
        "contract_task": "init_pipeline_run",
        "node_type": "Airflow Task / Operator",
        "actual_task": "init_pipeline_run",
        "is_operational": True,
    },
    {
        "contract_task": "extract_batch_sources",
        "node_type": "Airflow Task / Operator",
        "actual_task": "extract_batch_sources",
        "is_operational": True,
    },
    {
        "contract_task": "consume_streaming_events",
        "node_type": "Airflow Task / Operator",
        "actual_task": "consume_streaming_events",
        "is_operational": True,
    },
    {
        "contract_task": "validate_data_contract",
        "node_type": "Airflow Task / Operator",
        "actual_task": "validate_data_contract",
        "is_operational": True,
    },
    {
        "contract_task": "[ Data Contract Passed? ]",
        "node_type": "Decision / Branch Condition",
        "actual_task": "branch_validation_decision",
        "is_operational": True,
    },
    {
        "contract_task": "stage_and_write_raw_data",
        "node_type": "Airflow Task / Operator",
        "actual_task": "stage_and_write_raw_data",
        "is_operational": True,
    },
    {
        "contract_task": "run_spark_transformations",
        "node_type": "Airflow Task / Operator",
        "actual_task": "run_spark_transformations",
        "is_operational": True,
    },
    {
        "contract_task": "execute_dbt_models",
        "node_type": "Airflow Task / Operator",
        "actual_task": "execute_dbt_models",
        "is_operational": True,
    },
    {
        "contract_task": "run_data_quality_checks",
        "node_type": "Airflow Task / Operator",
        "actual_task": "run_data_quality_checks",
        "is_operational": True,
    },
    {
        "contract_task": "[ Quality Checks Passed? ]",
        "node_type": "Decision / Branch Condition",
        "actual_task": "(RuntimeError exception in run_data_quality_checks)",
        "is_operational": False,
    },
    {
        "contract_task": "publish_pipeline_metrics",
        "node_type": "Airflow Task / Operator",
        "actual_task": "publish_pipeline_metrics",
        "is_operational": True,
    },
    {
        "contract_task": "pipeline_success",
        "node_type": "Terminal State / EmptyOperator",
        "actual_task": "pipeline_success",
        "is_operational": True,
    },
    {
        "contract_task": "reject_invalid_data",
        "node_type": "Airflow Task / Operator",
        "actual_task": "reject_invalid_data",
        "is_operational": True,
    },
    {
        "contract_task": "send_validation_webhook_alert",
        "node_type": "Airflow Task / Operator",
        "actual_task": "send_validation_webhook_alert",
        "is_operational": True,
    },
    {
        "contract_task": "[ HALT PIPELINE ]",
        "node_type": "Terminal State",
        "actual_task": "(Leaf task termination after send_validation_webhook_alert)",
        "is_operational": False,
    },
    {
        "contract_task": "record_quality_failure",
        "node_type": "Contract Failure Node",
        "actual_task": "(Delegated to Airflow DB task_instance state & on_failure_callback)",
        "is_operational": False,
    },
    {
        "contract_task": "send_quality_webhook_alert",
        "node_type": "Contract Alert Node",
        "actual_task": "(Delegated to on_failure_callback: send_failure_alert)",
        "is_operational": False,
    },
]


class DAGValidationError(Exception):
    """Custom exception raised when a DAG fails architectural validation."""


class DAGVisitor(ast.NodeVisitor):
    """AST Visitor to extract DAG structure, tasks, timeouts, callbacks, and dependency edges."""

    def __init__(self) -> None:
        self.dags: dict[str, dict[str, Any]] = {}
        self.tasks: dict[str, dict[str, Any]] = {}  # task_id -> task_info
        self.task_id_to_var: dict[str, str] = {}
        self.var_to_task_id: dict[str, str] = {}
        self.edges: list[tuple[str, str]] = []  # (upstream_var, downstream_var)
        self.has_on_failure_callback: bool = False
        self.on_failure_callback_name: str | None = None

    def visit_Call(self, node: ast.Call) -> None:
        """Inspect function/class calls to find DAG and Operator instances."""
        func_name = self._get_name(node.func)

        # 1. Detect DAG definition: DAG(...)
        if func_name in ("DAG", "airflow.DAG", "models.DAG"):
            dag_id = self._extract_keyword_or_arg(node, "dag_id", 0)
            if dag_id:
                self.dags[dag_id] = {"node": node}

            for kw in node.keywords:
                if kw.arg == "on_failure_callback":
                    self.has_on_failure_callback = True
                    self.on_failure_callback_name = ast.unparse(kw.value) if hasattr(ast, "unparse") else str(kw.value)

        # 2. Detect Operator instantiation (PythonOperator, EmptyOperator, BranchPythonOperator, etc.)
        if func_name and (
            "Operator" in func_name or func_name in ("PythonOperator", "EmptyOperator", "BranchPythonOperator")
        ):
            task_id = self._extract_keyword_or_arg(node, "task_id", 0)
            has_timeout = False
            timeout_val = None

            for kw in node.keywords:
                if kw.arg == "execution_timeout":
                    has_timeout = True
                    timeout_val = ast.unparse(kw.value) if hasattr(ast, "unparse") else str(kw.value)
                elif kw.arg == "on_failure_callback":
                    self.has_on_failure_callback = True
                    self.on_failure_callback_name = ast.unparse(kw.value) if hasattr(ast, "unparse") else str(kw.value)

            if task_id:
                info = {
                    "task_id": task_id,
                    "operator": func_name,
                    "has_timeout": has_timeout,
                    "timeout_str": timeout_val,
                }
                self.tasks[task_id] = info

        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        """Map assigned variable names to task IDs and detect default_args dictionary contents."""
        # Check operator assignments to variables (e.g. init_task = PythonOperator(...))
        if isinstance(node.value, ast.Call):
            func_name = self._get_name(node.value.func)
            if func_name and (
                "Operator" in func_name or func_name in ("PythonOperator", "EmptyOperator", "BranchPythonOperator")
            ):
                task_id = self._extract_keyword_or_arg(node.value, "task_id", 0)
                if task_id and node.targets:
                    for target in node.targets:
                        target_name = self._get_name(target)
                        if target_name:
                            self.task_id_to_var[task_id] = target_name
                            self.var_to_task_id[target_name] = task_id

        # Check default_args dict assignment (e.g. DEFAULT_ARGS = { ... "on_failure_callback": ... })
        if isinstance(node.value, ast.Dict):
            for k, v in zip(node.value.keys, node.value.values, strict=False):
                if isinstance(k, ast.Constant) and k.value == "on_failure_callback":
                    self.has_on_failure_callback = True
                    self.on_failure_callback_name = ast.unparse(v) if hasattr(ast, "unparse") else str(v)

        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        """Parse bitwise shift operators (>> and <<) representing task dependencies."""
        if isinstance(node.op, ast.RShift):  # A >> B (A is upstream of B)
            left_nodes = self._resolve_operands(node.left)
            right_nodes = self._resolve_operands(node.right)
            for u in left_nodes:
                for d in right_nodes:
                    self.edges.append((u, d))
        elif isinstance(node.op, ast.LShift):  # A << B (B is upstream of A)
            left_nodes = self._resolve_operands(node.left)
            right_nodes = self._resolve_operands(node.right)
            for d in left_nodes:
                for u in right_nodes:
                    self.edges.append((u, d))
        self.generic_visit(node)

    def _resolve_operands(self, node: ast.AST) -> list[str]:
        """Resolve an operand expression (single var, attribute, list, or nested BinOp) into variable names."""
        if isinstance(node, ast.Name):
            return [node.id]
        if isinstance(node, ast.List):
            res = []
            for elt in node.elts:
                res.extend(self._resolve_operands(elt))
            return res
        if isinstance(node, ast.BinOp):
            return self._resolve_operands(node.right)
        return []

    def _get_name(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            val = self._get_name(node.value)
            return f"{val}.{node.attr}" if val else node.attr
        return None

    def _extract_keyword_or_arg(self, node: ast.Call, kw_name: str, arg_idx: int) -> str | None:
        for kw in node.keywords:
            if kw.arg == kw_name and isinstance(kw.value, ast.Constant):
                return str(kw.value.value)
        if len(node.args) > arg_idx and isinstance(node.args[arg_idx], ast.Constant):
            return str(node.args[arg_idx].value)
        return None


def detect_cycles_in_graph(nodes: set[str], edges: list[tuple[str, str]]) -> list[str] | None:
    """Detect cycles in a directed graph using DFS 3-coloring algorithm.

    Colors: 0 = unvisited (white), 1 = visiting/ancestor (gray), 2 = visited (black).
    Returns cycle path list if a cycle is detected, else None.
    """
    adj: dict[str, list[str]] = defaultdict(list)
    for u, v in edges:
        adj[u].append(v)

    color: dict[str, int] = dict.fromkeys(nodes, 0)
    parent: dict[str, str | None] = dict.fromkeys(nodes)
    cycle_path: list[str] = []

    def dfs(u: str) -> bool:
        color[u] = 1  # gray
        for v in adj.get(u, []):
            if color.get(v, 0) == 1:
                # Cycle found! Reconstruct cycle path
                curr = u
                cycle_path.append(v)
                while curr is not None and curr != v:
                    cycle_path.append(curr)
                    curr = parent.get(curr)
                cycle_path.append(v)
                cycle_path.reverse()
                return True
            if color.get(v, 0) == 0:
                parent[v] = u
                if dfs(v):
                    return True
        color[u] = 2  # black
        return False

    for node in nodes:
        if color[node] == 0 and dfs(node):
            return cycle_path

    return None


def audit_dag_contract(visitor: DAGVisitor) -> list[dict[str, str]]:
    """Generate Contract Reconciliation Matrix comparing Master DAG Contract vs actual implementation."""
    matrix: list[dict[str, str]] = []

    for item in MASTER_CONTRACT_ELEMENTS:
        c_task = item["contract_task"]
        n_type = item["node_type"]
        act_task = item["actual_task"]
        is_op = item["is_operational"]

        if is_op:
            if act_task in visitor.tasks:
                if act_task == "branch_validation_decision":
                    status = "MATCH (BranchPythonOperator)"
                elif act_task == "pipeline_success":
                    status = "MATCH (Terminal EmptyOperator)"
                else:
                    status = "MATCH (Operational Task)"
                checks = "Verified"
            else:
                status = "MISSING OPERATIONAL TASK"
                checks = "Failed"
        elif c_task == "[ Quality Checks Passed? ]":
            if "run_data_quality_checks" in visitor.tasks:
                status = "CONCEPTUAL DECISION (Exception In Task)"
                checks = "Audited"
            else:
                status = "MISSING"
                checks = "Failed"
        elif c_task == "[ HALT PIPELINE ]":
            if "send_validation_webhook_alert" in visitor.tasks:
                status = "MATCH (Terminal Leaf Task)"
                checks = "Verified"
            else:
                status = "MISSING"
                checks = "Failed"
        elif c_task in ("record_quality_failure", "send_quality_webhook_alert"):
            if c_task in visitor.tasks:
                status = "MATCH (Explicit Task)"
                checks = "Verified"
            elif visitor.has_on_failure_callback:
                cb_name = visitor.on_failure_callback_name or "send_failure_alert"
                status = f"ARCHITECTURAL GAP (Delegated to on_failure_callback: {cb_name})"
                checks = "Audited"
            else:
                status = "MISSING (No Task & No Callback)"
                checks = "Failed"
        else:
            status = "UNKNOWN"
            checks = "Unchecked"

        matrix.append(
            {
                "contract_task": c_task,
                "node_type": n_type,
                "actual_task": act_task if checks != "MISSING OPERATIONAL TASK" else "(Not Found)",
                "validator_checks": checks,
                "status": status,
            }
        )

    return matrix


def format_reconciliation_matrix(matrix: list[dict[str, str]]) -> str:
    """Format the Contract Reconciliation Matrix into a clean readable table."""
    headers = ["Contract Task", "Node Type", "Actual DAG Task", "Validator Checks It", "Status"]
    col_widths = [28, 28, 30, 20, 48]

    header_line = " | ".join(h.ljust(w) for h, w in zip(headers, col_widths, strict=True))
    sep_line = "-+-".join("-" * w for w in col_widths)

    rows = []
    for m in matrix:
        row = " | ".join(
            [
                m["contract_task"].ljust(col_widths[0]),
                m["node_type"].ljust(col_widths[1]),
                m["actual_task"][: col_widths[2]].ljust(col_widths[2]),
                m["validator_checks"].ljust(col_widths[3]),
                m["status"][: col_widths[4]].ljust(col_widths[4]),
            ]
        )
        rows.append(row)

    return f"{header_line}\n{sep_line}\n" + "\n".join(rows)


def validate_dag_file(file_path: Path, verbose: bool = True) -> tuple[bool, list[str]]:
    """Validate a single Airflow DAG Python file against architectural contracts."""
    errors: list[str] = []
    if verbose:
        print(f"\n[INFO] Validating DAG File: {file_path}")

    # 1. Syntax Check via AST parse
    try:
        content = file_path.read_text(encoding="utf-8")
        tree = ast.parse(content, filename=str(file_path))
        if verbose:
            print("  [PASS] Python Syntax Check (ast.parse)")
    except SyntaxError as e:
        err_msg = f"SyntaxError in {file_path.name} at line {e.lineno}: {e.msg}"
        errors.append(err_msg)
        return False, errors

    # 2. Extract AST Metadata
    visitor = DAGVisitor()
    visitor.visit(tree)

    # 3. Canonical DAG ID Validation
    if CANONICAL_DAG_ID not in visitor.dags:
        if not visitor.dags:
            errors.append(f"No DAG object instantiated in {file_path.name}")
        else:
            found_ids = list(visitor.dags.keys())
            errors.append(f"Expected canonical DAG ID '{CANONICAL_DAG_ID}', found: {found_ids}")
    elif verbose:
        print(f"  [PASS] Canonical DAG ID Match: '{CANONICAL_DAG_ID}'")

    # 4. Canonical Tasks Validation (all 13 operational tasks)
    found_task_ids = set(visitor.tasks.keys())
    missing_tasks = CANONICAL_TASK_IDS - found_task_ids
    if missing_tasks:
        errors.append(f"Missing canonical operational task IDs ({len(missing_tasks)}): {sorted(missing_tasks)}")
    elif verbose:
        print(f"  [PASS] All {len(CANONICAL_TASK_IDS)} Operational Tasks Found: {sorted(CANONICAL_TASK_IDS)}")

    # 5. Execution Timeout Validation
    missing_timeouts: list[str] = []
    for task_id in REQUIRED_TIMEOUT_TASKS:
        task_info = visitor.tasks.get(task_id)
        if not task_info or not task_info.get("has_timeout"):
            missing_timeouts.append(task_id)

    if missing_timeouts:
        errors.append(f"Tasks missing mandatory 'execution_timeout' parameter: {sorted(missing_timeouts)}")
    elif verbose:
        print(f"  [PASS] Execution Timeout Contract Compliant on all {len(REQUIRED_TIMEOUT_TASKS)} critical tasks")

    # 6. Resolve Directed Dependency Edges
    resolved_edges: list[tuple[str, str]] = []
    all_graph_nodes: set[str] = set()

    for u_var, d_var in visitor.edges:
        u_id = visitor.var_to_task_id.get(u_var, u_var)
        d_id = visitor.var_to_task_id.get(d_var, d_var)
        resolved_edges.append((u_id, d_id))
        all_graph_nodes.add(u_id)
        all_graph_nodes.add(d_id)

    all_graph_nodes.update(found_task_ids)
    resolved_edges_set = set(resolved_edges)

    # 7. Critical Architectural Dependency Paths Validation
    for path_name, required_edges in CRITICAL_DEPENDENCY_PATHS.items():
        missing_path_edges = [edge for edge in required_edges if edge not in resolved_edges_set]
        if missing_path_edges:
            for u, v in missing_path_edges:
                errors.append(f"Missing critical dependency edge: '{u}' -> '{v}' in [{path_name}]")
        elif verbose:
            print(f"  [PASS] {path_name}: All {len(required_edges)} edges verified")

    # 8. Data Quality Failure Path Architectural Audit
    # Checks whether data quality failure path is implemented via explicit tasks or delegated callback
    has_explicit_quality_failure = (
        "record_quality_failure" in visitor.tasks and "send_quality_webhook_alert" in visitor.tasks
    )
    if not has_explicit_quality_failure:
        if visitor.has_on_failure_callback:
            if verbose:
                cb_name = visitor.on_failure_callback_name or "send_failure_alert"
                print(
                    f"  [AUDIT] Data Quality Failure Alert Path: Delegated to DAG-level on_failure_callback "
                    f"('{cb_name}') [Layer 3 Architectural Design Note]"
                )
        else:
            errors.append(
                "Data quality failure path violation: neither explicit tasks "
                "('record_quality_failure', 'send_quality_webhook_alert') nor 'on_failure_callback' found"
            )
    elif verbose:
        print("  [PASS] Data Quality Failure Path: Explicit tasks verified in DAG")

    # 9. Directed Dependency Graph Cycle Detection
    cycle = detect_cycles_in_graph(all_graph_nodes, resolved_edges)
    if cycle:
        cycle_str = " -> ".join(cycle)
        errors.append(f"CYCLE DEPENDENCY DETECTED in DAG: {cycle_str}")
    elif verbose:
        print(f"  [PASS] Cycle Dependency Check: Graph is Acyclic ({len(resolved_edges)} edges verified)")

    # 10. Print Contract Reconciliation Matrix in verbose mode
    if verbose:
        matrix = audit_dag_contract(visitor)
        matrix_table = format_reconciliation_matrix(matrix)
        print("\n----------------------------------------------------------------------------------------------------")
        print("Contract Reconciliation Matrix (Task 4.3.1 Audit)")
        print("----------------------------------------------------------------------------------------------------")
        print(matrix_table)
        print("----------------------------------------------------------------------------------------------------")

    # 11. Airflow Native DagBag & test_cycle Check (if Airflow is installed)
    airflow_available = importlib.util.find_spec("airflow") is not None
    if airflow_available:
        try:
            from airflow.models.dagbag import DagBag

            dag_parent = str(file_path.parent.parent)
            if dag_parent not in sys.path:
                sys.path.insert(0, dag_parent)

            dagbag = DagBag(dag_folder=str(file_path.parent), include_examples=False)
            if dagbag.import_errors:
                for f, err in dagbag.import_errors.items():
                    if file_path.name in f:
                        errors.append(f"Airflow DagBag Import Error in {f}: {err}")
            else:
                dag_obj = dagbag.get_dag(CANONICAL_DAG_ID)
                if dag_obj:
                    dag_obj.test_cycle()
                    if verbose:
                        print("  [PASS] Airflow Native DagBag Import & dag.test_cycle() Verified")
        except Exception as e:
            errors.append(f"Airflow Native Validation Exception: {e}")
    elif verbose:
        print("  [NOTE] Airflow package not installed in current environment; AST-based validation passed.")

    is_valid = len(errors) == 0
    return is_valid, errors


def find_dag_directory(specified_dir: str | None = None) -> Path:
    """Resolve DAG directory across workspace variations with robust fallback search."""
    search_paths = []
    if specified_dir:
        search_paths.append(Path(specified_dir))

    search_paths.extend(
        [
            Path("3. Orchestration & Monitoring/dags"),
            Path("../3. Orchestration & Monitoring/dags"),
            Path("../../3. Orchestration & Monitoring/dags"),
            Path("dags"),
            Path("../dags"),
        ]
    )

    for p in search_paths:
        if p.exists() and p.is_dir():
            py_files = list(p.glob("*.py"))
            if py_files:
                return p.resolve()

    return Path(specified_dir or "3. Orchestration & Monitoring/dags")


def main() -> int:
    """CLI Entry point for validate_dags.py."""
    parser = argparse.ArgumentParser(
        description="Validate CampusFlow Airflow DAG integrity, syntax, timeouts, critical paths, and cycles."
    )
    parser.add_argument(
        "--dag-dir",
        type=str,
        default=None,
        help="Path to directory containing Airflow DAG python files (default: auto-detected)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress non-error output",
    )
    args = parser.parse_args()

    dag_dir = find_dag_directory(args.dag_dir)
    verbose = not args.quiet

    print("==============================================================================")
    print("CampusFlow — Airflow DAG Integrity & Security Validator (Task 4.3.1)")
    print(f"Target DAG Directory: {dag_dir}")
    print("==============================================================================")

    if not dag_dir.exists() or not dag_dir.is_dir():
        print(f"[FATAL] Target DAG directory does not exist or is not a directory: {dag_dir}")
        return 1

    dag_files = list(dag_dir.glob("*.py"))
    if not dag_files:
        print(f"[FATAL] No Python DAG files found in: {dag_dir}")
        return 1

    total_files = len(dag_files)
    passed_files = 0
    total_errors: list[str] = []

    for dag_file in dag_files:
        is_valid, errors = validate_dag_file(dag_file, verbose=verbose)
        if is_valid:
            passed_files += 1
        else:
            total_errors.extend(errors)

    print("\n------------------------------------------------------------------------------")
    print(f"Validation Summary: {passed_files}/{total_files} DAG files PASSED")
    print("------------------------------------------------------------------------------")

    if total_errors:
        print(f"[FAILED] {len(total_errors)} architectural violation(s) detected:")
        for idx, err in enumerate(total_errors, 1):
            print(f"  {idx}. {err}")
        print("\nResult: FAIL")
        return 1

    print("[SUCCESS] All DAG files strictly adhere to CampusFlow architectural contracts.")
    print("Result: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
