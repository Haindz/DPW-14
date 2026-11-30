"""Unit tests for CD Deployment Verification Script (scripts/verify_deployment.py).

Contract Reference: Task 4.5 Section 5.
Covers all 13 mandatory deployment verification scenarios using mocked API responses.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from scripts.verify_deployment import (
    check_commit_match,
    evaluate_dag_verification,
    main,
    parse_args,
)

SAMPLE_COMMIT = "d5f75a03f864ba13700025e2122b4027700ca406"
OLD_COMMIT = "b68c391c9caefc9f468aa3c570b01c6efdc60764"
OTHER_COMMIT = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2"


def make_dag_data(
    dag_id: str = "campusflow_canteen_e2e_dag",
    bundle_name: str = "campusflow_repo",
    bundle_version: str = SAMPLE_COMMIT,
    is_paused: bool = False,
    is_active: bool = True,
    has_import_errors: bool = False,
) -> dict[str, Any]:
    """Helper to create simulated Airflow DAG API response."""
    return {
        "dag_id": dag_id,
        "bundle_name": bundle_name,
        "bundle_version": bundle_version,
        "is_paused": is_paused,
        "is_active": is_active,
        "has_import_errors": has_import_errors,
    }


def make_import_errors_data(errors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Helper to create simulated Airflow importErrors API response."""
    err_list = errors or []
    return {
        "import_errors": err_list,
        "total_entries": len(err_list),
    }


# -----------------------------------------------------------------------------
# 1. Commit SHA Match Test
# -----------------------------------------------------------------------------
def test_commit_sha_match():
    """Test 1: Verification succeeds when bundle_version matches target commit SHA."""
    dag = make_dag_data(bundle_version=SAMPLE_COMMIT)
    errs = make_import_errors_data()
    passed, reasons, metrics = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is True
    assert len(reasons) == 0
    assert metrics["bundle_version"] == SAMPLE_COMMIT


# -----------------------------------------------------------------------------
# 2. Commit SHA Mismatch Test
# -----------------------------------------------------------------------------
def test_commit_sha_mismatch():
    """Test 2: Verification fails when commit SHA does not match."""
    dag = make_dag_data(bundle_version=OTHER_COMMIT)
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("Commit SHA mismatch" in r for r in reasons)


# -----------------------------------------------------------------------------
# 3. DAG Not Found (404)
# -----------------------------------------------------------------------------
@patch("scripts.verify_deployment.get_auth_token", return_value="mock-token")
@patch("scripts.verify_deployment.fetch_api_json")
def test_dag_not_found(mock_fetch, _):
    """Test 3: Script exits with code 1 when DAG endpoint returns 404 Not Found."""
    mock_fetch.return_value = (404, None, "HTTP 404: Not Found")
    code = main(
        [
            "--commit-sha",
            SAMPLE_COMMIT,
            "--airflow-url",
            "http://mock-airflow:8080",
            "--timeout",
            "1",
            "--poll-interval",
            "1",
        ]
    )
    assert code == 1


# -----------------------------------------------------------------------------
# 4. DAG Paused Test
# -----------------------------------------------------------------------------
def test_dag_paused():
    """Test 4: Verification fails when DAG is paused (is_paused == True)."""
    dag = make_dag_data(is_paused=True)
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("paused" in r.lower() for r in reasons)


# -----------------------------------------------------------------------------
# 5. DAG Inactive Test
# -----------------------------------------------------------------------------
def test_dag_inactive():
    """Test 5: Verification fails when DAG is inactive (is_active == False)."""
    dag = make_dag_data(is_active=False)
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("inactive" in r.lower() for r in reasons)


# -----------------------------------------------------------------------------
# 6. Import Error Detected Test
# -----------------------------------------------------------------------------
def test_import_error_detected():
    """Test 6: Verification fails when DAG reports import errors or has entries in importErrors."""
    # Case A: has_import_errors flag True
    dag = make_dag_data(has_import_errors=True)
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("import error" in r.lower() for r in reasons)

    # Case B: importErrors endpoint has error for target DAG
    dag_clean = make_dag_data(has_import_errors=False)
    errs_with_entry = make_import_errors_data(
        errors=[
            {
                "filename": "/tmp/dag_bundles/campusflow_canteen_e2e_dag.py",
                "stacktrace": "SyntaxError: invalid syntax",
            }
        ]
    )
    passed_b, reasons_b, _ = evaluate_dag_verification(
        dag_data=dag_clean,
        import_errors_data=errs_with_entry,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed_b is False
    assert any("import error detected" in r.lower() for r in reasons_b)


# -----------------------------------------------------------------------------
# 7. Bundle Name Mismatch Test
# -----------------------------------------------------------------------------
def test_bundle_name_mismatch():
    """Test 7: Verification fails when bundle name does not match expected bundle."""
    dag = make_dag_data(bundle_name="wrong_bundle_name")
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("bundle name mismatch" in r.lower() for r in reasons)


# -----------------------------------------------------------------------------
# 8. Bundle Version Stale Test
# -----------------------------------------------------------------------------
def test_bundle_version_stale():
    """Test 8: Verification fails when bundle version still points to previous/stale commit."""
    dag = make_dag_data(bundle_version=OLD_COMMIT)
    errs = make_import_errors_data()
    passed, reasons, _ = evaluate_dag_verification(
        dag_data=dag,
        import_errors_data=errs,
        expected_commit=SAMPLE_COMMIT,
        expected_bundle="campusflow_repo",
        expected_dag_id="campusflow_canteen_e2e_dag",
    )
    assert passed is False
    assert any("Commit SHA mismatch" in r for r in reasons)


# -----------------------------------------------------------------------------
# 9. API Timeout Test
# -----------------------------------------------------------------------------
@patch("scripts.verify_deployment.get_auth_token", return_value="mock-token")
@patch("scripts.verify_deployment.fetch_api_json")
def test_api_timeout(mock_fetch, _):
    """Test 9: Script exits with code 1 when verification conditions are never met within timeout."""
    # Stale commit returned continuously
    mock_fetch.return_value = (200, make_dag_data(bundle_version=OLD_COMMIT), "")
    code = main(
        [
            "--commit-sha",
            SAMPLE_COMMIT,
            "--airflow-url",
            "http://mock-airflow:8080",
            "--timeout",
            "1",
            "--poll-interval",
            "1",
        ]
    )
    assert code == 1


# -----------------------------------------------------------------------------
# 10. API Authentication Failure Test
# -----------------------------------------------------------------------------
@patch("scripts.verify_deployment.get_auth_token", return_value=None)
def test_api_auth_failure(_):
    """Test 10: Script exits with code 1 when authentication token cannot be obtained."""
    code = main(
        [
            "--commit-sha",
            SAMPLE_COMMIT,
            "--airflow-url",
            "http://mock-airflow:8080",
            "--timeout",
            "1",
            "--poll-interval",
            "1",
        ]
    )
    assert code == 1


# -----------------------------------------------------------------------------
# 11. API HTTP Error Test (500 Internal Server Error)
# -----------------------------------------------------------------------------
@patch("scripts.verify_deployment.get_auth_token", return_value="mock-token")
@patch("scripts.verify_deployment.fetch_api_json")
def test_api_http_error(mock_fetch, _):
    """Test 11: Script handles 500 Internal Server Error and exits with 1 upon timeout."""
    mock_fetch.return_value = (500, None, "HTTP 500: Internal Server Error")
    code = main(
        [
            "--commit-sha",
            SAMPLE_COMMIT,
            "--airflow-url",
            "http://mock-airflow:8080",
            "--timeout",
            "1",
            "--poll-interval",
            "1",
        ]
    )
    assert code == 1


# -----------------------------------------------------------------------------
# 12. Polling Retry Success Test
# -----------------------------------------------------------------------------
@patch("scripts.verify_deployment.get_auth_token", return_value="mock-token")
@patch("scripts.verify_deployment.fetch_api_json")
def test_polling_retry_success(mock_fetch, _):
    """Test 12: Script successfully retries across polling cycles and succeeds when commit updates."""
    # Attempt 1: Old commit (stale)
    # Attempt 2: New commit (success)
    stale_dag = make_dag_data(bundle_version=OLD_COMMIT)
    fresh_dag = make_dag_data(bundle_version=SAMPLE_COMMIT)
    errs = make_import_errors_data()

    mock_fetch.side_effect = [
        (200, stale_dag, ""),  # attempt 1: dag
        (200, errs, ""),  # attempt 1: import errors
        (200, fresh_dag, ""),  # attempt 2: dag
        (200, errs, ""),  # attempt 2: import errors
    ]

    code = main(
        [
            "--commit-sha",
            SAMPLE_COMMIT,
            "--airflow-url",
            "http://mock-airflow:8080",
            "--timeout",
            "10",
            "--poll-interval",
            "1",
        ]
    )
    assert code == 0
    assert mock_fetch.call_count >= 2


# -----------------------------------------------------------------------------
# 13. Mock Success Flag Test
# -----------------------------------------------------------------------------
def test_mock_success():
    """Test 13: Script exits with code 0 immediately when --mock-success is specified."""
    code = main(["--mock-success"])
    assert code == 0


# -----------------------------------------------------------------------------
# Additional Helper Tests
# -----------------------------------------------------------------------------
def test_check_commit_match_helper():
    """Verify commit SHA matcher supports full match and short SHA prefixes."""
    full = "d5f75a03f864ba13700025e2122b4027700ca406"
    short = "d5f75a0"
    other = "b68c391"

    assert check_commit_match(full, full) is True
    assert check_commit_match(full, short) is True
    assert check_commit_match(short, full) is True
    assert check_commit_match(full, other) is False
    assert check_commit_match("", full) is False


def test_parse_args_validation(monkeypatch):
    """Verify CLI parser requires commit-sha unless mock-success is present."""
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.delenv("GITEA_SHA", raising=False)
    with pytest.raises(SystemExit):
        parse_args([])

    args = parse_args(["--commit-sha", "abc1234"])
    assert args.commit_sha == "abc1234"
    assert args.dag_id == "campusflow_canteen_e2e_dag"
    assert args.bundle_name == "campusflow_repo"
    assert args.timeout == 180
    assert args.poll_interval == 5
