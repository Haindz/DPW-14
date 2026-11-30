"""Contract Tests for Gitea Actions CI/CD Workflow (.gitea/workflows/ci-cd.yaml).

Contract & Specification Reference:
- Layer 4 Contract: 05-LAYER-4-CI-CD-AND-DEPLOYMENT.md
- Task 4.3 (Section 4.D & Section 5)
- Task 4.5 (Section 6 & Section 9)
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

WORKFLOW_PATH = Path(".gitea/workflows/ci-cd.yaml")


@pytest.fixture
def workflow_yaml() -> dict:
    """Load and parse .gitea/workflows/ci-cd.yaml."""
    p = WORKFLOW_PATH if WORKFLOW_PATH.exists() else Path("../.gitea/workflows/ci-cd.yaml")
    assert p.exists(), f"Workflow file missing: {p}"
    content = p.read_text(encoding="utf-8")
    return yaml.safe_load(content)


def test_workflow_file_exists():
    """Verify workflow file is present at .gitea/workflows/ci-cd.yaml."""
    p = WORKFLOW_PATH if WORKFLOW_PATH.exists() else Path("../.gitea/workflows/ci-cd.yaml")
    assert p.is_file(), f"Workflow file missing at {p}"


def test_workflow_triggers_on_push_and_pr_main(workflow_yaml: dict):
    """Verify workflow triggers on push and pull_request to main branch."""
    # PyYAML may parse 'on' as boolean True unless quoted
    triggers = workflow_yaml.get("on") or workflow_yaml.get(True)
    assert triggers is not None, "Workflow must define trigger events (on:)"

    assert "push" in triggers, "Workflow must trigger on push"
    assert "branches" in triggers["push"], "Push trigger must specify target branches"
    assert "main" in triggers["push"]["branches"], "Push trigger must include 'main' branch"

    assert "pull_request" in triggers, "Workflow must trigger on pull_request"
    assert "branches" in triggers["pull_request"], "PR trigger must specify target branches"
    assert "main" in triggers["pull_request"]["branches"], "PR trigger must include 'main' branch"


def test_workflow_defines_all_four_ci_cd_stages(workflow_yaml: dict):
    """Verify all 4 required CI/CD stages exist: lint-and-format, unit-tests, dag-validation, verify-deployment."""
    jobs = workflow_yaml.get("jobs", {})
    assert "lint-and-format" in jobs, "Stage 1 'lint-and-format' job missing"
    assert "unit-tests" in jobs, "Stage 2 'unit-tests' job missing"
    assert "dag-validation" in jobs, "Stage 3 'dag-validation' job missing"
    assert "verify-deployment" in jobs, "Stage 4 'verify-deployment' job missing"


def test_workflow_job_dependencies_sequence(workflow_yaml: dict):
    """Verify sequential dependency chain: lint-and-format -> unit-tests -> dag-validation -> verify-deployment."""
    jobs = workflow_yaml.get("jobs", {})

    # Stage 2 requires Stage 1
    unit_tests = jobs["unit-tests"]
    assert unit_tests.get("needs") == "lint-and-format" or "lint-and-format" in unit_tests.get("needs", [])

    # Stage 3 requires Stage 2
    dag_val = jobs["dag-validation"]
    assert dag_val.get("needs") == "unit-tests" or "unit-tests" in dag_val.get("needs", [])

    # Stage 4 requires Stage 3
    verify_dep = jobs["verify-deployment"]
    assert verify_dep.get("needs") == "dag-validation" or "dag-validation" in verify_dep.get("needs", [])


def test_workflow_verify_deployment_conditions(workflow_yaml: dict):
    """Verify verify-deployment job runs exclusively on main branch push."""
    jobs = workflow_yaml.get("jobs", {})
    verify_dep = jobs.get("verify-deployment", {})
    cond = str(verify_dep.get("if", ""))
    assert "push" in cond, "verify-deployment must check for push event"
    assert "main" in cond, "verify-deployment must target main branch"


def test_workflow_uses_valid_runner_labels(workflow_yaml: dict):
    """Verify runs-on specifies registered act_runner labels (ubuntu-latest or python-3.11)."""
    valid_labels = {"ubuntu-latest", "python-3.11"}
    jobs = workflow_yaml.get("jobs", {})

    for job_id, job_data in jobs.items():
        runs_on = job_data.get("runs-on")
        if isinstance(runs_on, list):
            assert any(lbl in valid_labels for lbl in runs_on), f"Job '{job_id}' invalid runs-on: {runs_on}"
        else:
            assert runs_on in valid_labels, f"Job '{job_id}' invalid runs-on: {runs_on}"


def test_workflow_steps_command_coverage(workflow_yaml: dict):
    """Verify mandatory commands exist in job steps: ruff, pytest, validate_dags.py, verify_deployment.py."""
    jobs = workflow_yaml.get("jobs", {})

    # 1. Lint and format steps
    lint_steps = jobs["lint-and-format"].get("steps", [])
    lint_cmds = [s.get("run", "") for s in lint_steps if "run" in s]
    assert any("ruff check" in c for c in lint_cmds), "lint-and-format must run 'ruff check'"
    assert any("ruff format" in c and "--check" in c for c in lint_cmds), (
        "lint-and-format must run 'ruff format --check'"
    )

    # 2. Pytest steps
    test_steps = jobs["unit-tests"].get("steps", [])
    test_cmds = [s.get("run", "") for s in test_steps if "run" in s]
    assert any("pytest" in c for c in test_cmds), "unit-tests must run 'pytest'"

    # 3. DAG validation steps
    dag_steps = jobs["dag-validation"].get("steps", [])
    dag_cmds = [s.get("run", "") for s in dag_steps if "run" in s]
    assert any("validate_dags.py" in c for c in dag_cmds), "dag-validation must execute 'validate_dags.py'"

    # 4. Verify deployment steps
    verify_steps = jobs["verify-deployment"].get("steps", [])
    verify_cmds = [s.get("run", "") for s in verify_steps if "run" in s]
    assert any("verify_deployment.py" in c for c in verify_cmds), (
        "verify-deployment must execute 'verify_deployment.py'"
    )
