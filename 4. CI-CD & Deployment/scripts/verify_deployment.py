#!/usr/bin/env python3
"""CampusFlow — CD Deployment Verification Script.

Part of Layer 4: CI/CD & Deployment (Phase 4.5).
Verifies that the Airflow GitDagBundle has synchronized the target Git commit
and that the canonical DAG is active, unpaused, and free of import errors.

Pipeline Flow:
Git Push -> Gitea Actions -> CI Validation -> GitDagBundle Sync -> Deployment Verification -> PASS/FAIL
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("verify_deployment")


def parse_args(args: list[str] | None = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Verify Airflow GitDagBundle deployment for CampusFlow pipeline.")
    parser.add_argument(
        "--commit-sha",
        dest="commit_sha",
        type=str,
        default=os.environ.get("GITHUB_SHA") or os.environ.get("GITEA_SHA") or "",
        help="Target Git commit SHA expected to be synchronized in Airflow.",
    )
    parser.add_argument(
        "--dag-id",
        dest="dag_id",
        type=str,
        default="campusflow_canteen_e2e_dag",
        help="Target DAG ID to verify (default: campusflow_canteen_e2e_dag).",
    )
    parser.add_argument(
        "--bundle-name",
        dest="bundle_name",
        type=str,
        default="campusflow_repo",
        help="Expected GitDagBundle name (default: campusflow_repo).",
    )
    parser.add_argument(
        "--airflow-url",
        dest="airflow_url",
        type=str,
        default=os.environ.get("AIRFLOW_API_URL") or os.environ.get("AIRFLOW_URL") or "http://airflow-api-server:8080",
        help="Base URL of the Airflow API Server (default: http://airflow-api-server:8080).",
    )
    parser.add_argument(
        "--timeout",
        dest="timeout",
        type=int,
        default=180,
        help="Maximum timeout in seconds to wait for deployment sync (default: 180).",
    )
    parser.add_argument(
        "--poll-interval",
        dest="poll_interval",
        type=int,
        default=5,
        help="Interval in seconds between polling checks (default: 5).",
    )
    parser.add_argument(
        "--mock-success",
        dest="mock_success",
        action="store_true",
        help="Simulate successful deployment verification (used in dry-run/mock testing).",
    )

    parsed = parser.parse_args(args)
    if not parsed.mock_success and not parsed.commit_sha:
        parser.error("--commit-sha is required unless --mock-success is specified.")

    # Normalize Airflow URL (strip trailing slash)
    parsed.airflow_url = parsed.airflow_url.rstrip("/")
    return parsed


def get_auth_token(airflow_url: str, env_token: str | None = None) -> str | None:
    """Retrieve JWT access token from Airflow SimpleAuthManager or environment variable.

    Returns the Bearer token string, or None if authentication fails.
    """
    if env_token:
        return env_token

    env_var_token = os.environ.get("AIRFLOW_API_TOKEN") or os.environ.get("AIRFLOW_TOKEN")
    if env_var_token:
        return env_var_token

    token_url = f"{airflow_url}/auth/token"
    try:
        req = urllib.request.Request(token_url, method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status in (200, 201):
                body = json.loads(resp.read().decode("utf-8"))
                return body.get("access_token")
            logger.warning("Auth token endpoint (%s) returned unexpected status %d", token_url, resp.status)
    except urllib.error.HTTPError as exc:
        logger.warning("Auth token endpoint (%s) returned HTTP %d: %s", token_url, exc.code, exc.reason)
    except Exception as exc:
        logger.warning("Unable to reach auth token endpoint (%s): %s", token_url, exc)

    return None


def fetch_api_json(url: str, token: str | None = None, timeout: int = 10) -> tuple[int, dict[str, Any] | None, str]:
    """Fetch JSON from Airflow REST API with authorization header.

    Returns (status_code, json_dict, error_message).
    """
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return resp.status, data, ""
    except urllib.error.HTTPError as exc:
        msg = f"HTTP {exc.code}: {exc.reason}"
        try:
            err_body = exc.read().decode("utf-8")
            msg += f" - {err_body}"
        except Exception:
            pass
        return exc.code, None, msg
    except urllib.error.URLError as exc:
        return 0, None, f"URL Error: {exc.reason}"
    except Exception as exc:
        return 0, None, f"Request failed: {exc}"


def check_commit_match(actual_version: str, expected_commit: str) -> bool:
    """Check if actual bundle version matches expected commit SHA (full or short)."""
    if not actual_version or not expected_commit:
        return False
    act = actual_version.strip().lower()
    exp = expected_commit.strip().lower()
    return act == exp or act.startswith(exp) or exp.startswith(act)


def evaluate_dag_verification(
    dag_data: dict[str, Any] | None,
    import_errors_data: dict[str, Any] | None,
    expected_commit: str,
    expected_bundle: str,
    expected_dag_id: str,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Evaluate DAG metadata and import errors against deployment contract.

    Returns (is_passed, failure_reasons, audit_metrics).
    """
    reasons: list[str] = []
    metrics: dict[str, Any] = {
        "dag_id": None,
        "bundle_name": None,
        "bundle_version": None,
        "is_paused": None,
        "is_active": None,
        "has_import_errors": None,
        "import_errors_count": 0,
    }

    if not dag_data:
        reasons.append("No DAG data received from Airflow API")
        return False, reasons, metrics

    # 1. DAG ID
    actual_dag_id = dag_data.get("dag_id")
    metrics["dag_id"] = actual_dag_id
    if actual_dag_id != expected_dag_id:
        reasons.append(f"DAG ID mismatch: expected '{expected_dag_id}', got '{actual_dag_id}'")

    # 2. Bundle Name
    actual_bundle = dag_data.get("bundle_name")
    metrics["bundle_name"] = actual_bundle
    if actual_bundle != expected_bundle:
        reasons.append(f"Bundle name mismatch: expected '{expected_bundle}', got '{actual_bundle}'")

    # 3. Bundle Version (Commit SHA)
    actual_version = dag_data.get("bundle_version", "")
    metrics["bundle_version"] = actual_version
    if not check_commit_match(actual_version, expected_commit):
        reasons.append(
            f"Commit SHA mismatch: expected '{expected_commit}', but Airflow bundle version is '{actual_version}'"
        )

    # 4. Unpaused Check
    is_paused = dag_data.get("is_paused")
    metrics["is_paused"] = is_paused
    if is_paused is True:
        reasons.append("DAG is paused (is_paused == true)")

    # 5. Active Check
    is_active = dag_data.get("is_active")
    metrics["is_active"] = is_active
    if is_active is False:
        reasons.append("DAG is inactive (is_active == false)")

    # 6. Has Import Errors Flag
    has_import_errors = dag_data.get("has_import_errors")
    metrics["has_import_errors"] = has_import_errors
    if has_import_errors is True:
        reasons.append("DAG reports import errors (has_import_errors == true)")

    # 7. Import Errors Endpoint Inspection
    if import_errors_data:
        err_list = import_errors_data.get("import_errors", [])
        total_errs = import_errors_data.get("total_entries", len(err_list))
        metrics["import_errors_count"] = total_errs

        # Check if any error pertains to this DAG file
        for err in err_list:
            filename = str(err.get("filename", ""))
            stacktrace = str(err.get("stacktrace", ""))
            if expected_dag_id in filename or expected_dag_id in stacktrace:
                reasons.append(f"Import error detected for DAG: {filename} -> {stacktrace[:100]}...")

    is_passed = len(reasons) == 0
    return is_passed, reasons, metrics


def poll_deployment_verification(
    airflow_url: str,
    dag_id: str,
    commit_sha: str,
    bundle_name: str,
    timeout: int = 180,
    poll_interval: int = 5,
) -> tuple[bool, dict[str, Any], float]:
    """Poll Airflow API until deployment verification succeeds or timeout expires.

    Returns (success, final_metrics, elapsed_seconds).
    """
    start_time = time.time()
    last_reasons: list[str] = ["Initial check not started"]
    last_metrics: dict[str, Any] = {}
    attempt = 0

    logger.info("=================================================================")
    logger.info("Starting CD Deployment Verification")
    logger.info("Target Airflow URL : %s", airflow_url)
    logger.info("Target DAG ID      : %s", dag_id)
    logger.info("Expected Bundle    : %s", bundle_name)
    logger.info("Expected Commit SHA: %s", commit_sha)
    logger.info("Timeout / Interval : %ds / %ds", timeout, poll_interval)
    logger.info("=================================================================")

    while time.time() - start_time < timeout:
        attempt += 1
        elapsed = time.time() - start_time

        # 1. Acquire Token
        token = get_auth_token(airflow_url)
        if not token:
            logger.warning("[Poll %d | +%.1fs] Failed to obtain authentication token", attempt, elapsed)
            time.sleep(poll_interval)
            continue

        # 2. Fetch DAG metadata
        dag_url = f"{airflow_url}/api/v2/dags/{dag_id}"
        status_code, dag_data, err_msg = fetch_api_json(dag_url, token=token)

        if status_code != 200 or not dag_data:
            logger.info(
                "[Poll %d | +%.1fs] DAG query returned status %d (%s)",
                attempt,
                elapsed,
                status_code,
                err_msg,
            )
            time.sleep(poll_interval)
            continue

        # 3. Fetch Import Errors
        err_url = f"{airflow_url}/api/v2/importErrors"
        _, err_data, _ = fetch_api_json(err_url, token=token)

        # 4. Evaluate Criteria
        passed, reasons, metrics = evaluate_dag_verification(
            dag_data=dag_data,
            import_errors_data=err_data,
            expected_commit=commit_sha,
            expected_bundle=bundle_name,
            expected_dag_id=dag_id,
        )
        last_reasons = reasons
        last_metrics = metrics

        if passed:
            total_duration = time.time() - start_time
            logger.info(
                "[SUCCESS] Deployment verified in %.2fs (Attempt %d): bundle_version=%s, paused=%s, import_errors=%s",
                total_duration,
                attempt,
                metrics.get("bundle_version"),
                metrics.get("is_paused"),
                metrics.get("has_import_errors"),
            )
            return True, metrics, total_duration

        logger.info(
            "[Poll %d | +%.1fs] Waiting for sync (pending: %s)",
            attempt,
            elapsed,
            "; ".join(reasons),
        )
        time.sleep(poll_interval)

    total_duration = time.time() - start_time
    logger.error(
        "[TIMEOUT] Deployment verification failed after %.2fs. Last failure reasons: %s",
        total_duration,
        "; ".join(last_reasons),
    )
    return False, last_metrics, total_duration


def main(cli_args: list[str] | None = None) -> int:
    """Main CLI entry point."""
    args = parse_args(cli_args)

    if args.mock_success:
        logger.info("=================================================================")
        logger.info("[MOCK SUCCESS] --mock-success mode active.")
        logger.info("Simulated deployment verification passed with exit code 0.")
        logger.info("=================================================================")
        return 0

    success, metrics, duration = poll_deployment_verification(
        airflow_url=args.airflow_url,
        dag_id=args.dag_id,
        commit_sha=args.commit_sha,
        bundle_name=args.bundle_name,
        timeout=args.timeout,
        poll_interval=args.poll_interval,
    )

    print("\n" + "=" * 70)
    print("DEPLOYMENT VERIFICATION SUMMARY")
    print("=" * 70)
    print(f"Result              : {'PASS' if success else 'FAIL'}")
    print(f"Elapsed Duration    : {duration:.2f} seconds")
    print(f"Expected Commit SHA : {args.commit_sha}")
    print(f"Actual Bundle Vers  : {metrics.get('bundle_version')}")
    print(f"Target Bundle Name  : {metrics.get('bundle_name')}")
    print(f"DAG Identifier      : {metrics.get('dag_id')}")
    print(f"DAG Paused State    : {metrics.get('is_paused')}")
    print(f"DAG Import Errors   : {metrics.get('has_import_errors')}")
    print(f"Total Import Errors : {metrics.get('import_errors_count')}")
    print("=" * 70)

    if success:
        logger.info("CD Deployment verification completed successfully. Exit code: 0")
        return 0

    logger.error("CD Deployment verification failed. Exit code: 1")
    return 1


if __name__ == "__main__":
    sys.exit(main())
