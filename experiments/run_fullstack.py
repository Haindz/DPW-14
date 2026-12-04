"""Full-Stack Container Experiment Runner for CampusFlow UAS (Task 8.4.4).

Executes E0-E4 experiments serially through the live Docker CampusFlow pipeline:
  MinIO S3 Input Landing -> Airflow 3.4 REST API Trigger & Polling
  -> validate_data_contract -> Branch [VALID -> Spark Bronze/Silver/Postgres -> dbt -> Metrics
                                      | INVALID -> Reject Quarantine -> Webhook Alert]
  -> Independent Ground Truth Evaluation & Full Evidence Archiving.

Strictly isolated from:
  - Production `warehouse_db` (uses separate `warehouse_exp_db`)
  - Operational MinIO paths (uses `output_namespace`)
  - Validation-Boundary results (`experiments/results/`) & historical pilot (`experiments/pilot_results/`)
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import csv
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import boto3
from botocore.config import Config
import psycopg2
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments import compute_canonical_sha256
from experiments.collector import (
    _extract_event_timestamps,
    _extract_timeliness_summary,
    compare_against_ground_truth,
    export_experiment_results,
)
from experiments.config import ExperimentRunConfig, build_run_configs_for_group
from experiments.fault_injector import inject_faults
from experiments.ground_truth import CANONICAL_FIELDS, generate_baseline_ground_truth
from experiments.run_experiment import (
    SCENARIO_CODE_MAP,
    _derive_reference_time,
    _discover_dataset_manifest,
    _verify_dataset_integrity,
)

FULLSTACK_RUN_ARTIFACTS: Tuple[str, ...] = (
    "run_manifest.json",
    "ground_truth_manifest.json",
    "injected_dataset.json",
    "valid_output.json",
    "quarantine_output.json",
    "fullstack_pipeline_evidence.json",
    "experiment_result.json",
    "execution_log.txt",
)

AIRFLOW_BASE_URL = "http://localhost:8080"
MINIO_HOST_URL = "http://localhost:9000"
MINIO_BUCKET = "campusflow"
POSTGRES_HOST = "localhost"
POSTGRES_PORT = 5432
DAG_ID = "campusflow_canteen_e2e_dag"
EXPERIMENT_DB_NAME = "warehouse_exp_db"


def _load_dotenv_map(env_path: Path = PROJECT_ROOT / ".env") -> Dict[str, str]:
    vals: Dict[str, str] = {}
    if not env_path.exists():
        return vals
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        vals[k.strip()] = v.strip()
    return vals


def _get_host_s3_client(env_map: Dict[str, str]):
    return boto3.client(
        "s3",
        endpoint_url=MINIO_HOST_URL,
        aws_access_key_id=env_map.get("MINIO_ROOT_USER", "minioadmin"),
        aws_secret_access_key=env_map.get("MINIO_ROOT_PASSWORD", "minioadmin123"),
        config=Config(signature_version="s3v4"),
        region_name=env_map.get("AWS_DEFAULT_REGION", "us-east-1"),
    )


def _get_airflow_token(env_map: Dict[str, str], airflow_url: str = AIRFLOW_BASE_URL) -> str:
    username = env_map.get("AIRFLOW_ADMIN_USERNAME", "admin")
    password = env_map.get("AIRFLOW_ADMIN_PASSWORD", "admin")
    resp = requests.post(
        f"{airflow_url}/auth/token",
        json={"username": username, "password": password},
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Airflow JWT authentication failed ({resp.status_code}): {resp.text}")
    tok = resp.json().get("access_token")
    if not tok:
        raise RuntimeError(f"Missing access_token in Airflow auth response: {resp.text}")
    return str(tok)


def _query_postgres_counts(
    db_name: str,
    env_map: Dict[str, str],
    batch_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Query PostgreSQL warehouse row counts (read-only verification)."""
    user = env_map.get("WAREHOUSE_DB_USER", "warehouse_user")
    password = env_map.get("WAREHOUSE_DB_PASSWORD", "warehouse_secret123")
    conn = psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=db_name,
        user=user,
        password=password,
        connect_timeout=5,
    )
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT to_regclass('staging.stg_canteen_transactions'), "
            "to_regclass('gold.fct_canteen_transactions'), "
            "to_regclass('gold.agg_daily_stall_revenue')"
        )
        stg_reg, fct_reg, agg_reg = cur.fetchone()
        out: Dict[str, Any] = {
            "db_name": db_name,
            "staging_total_rows": None,
            "staging_batch_rows": None,
            "gold_fct_rows": None,
            "gold_distinct_txn_ids": None,
            "gold_agg_rows": None,
        }
        if stg_reg:
            cur.execute("SELECT count(*) FROM staging.stg_canteen_transactions")
            out["staging_total_rows"] = int(cur.fetchone()[0])
            if batch_id:
                cur.execute(
                    "SELECT count(*) FROM staging.stg_canteen_transactions WHERE _batch_id = %s",
                    (batch_id,),
                )
                out["staging_batch_rows"] = int(cur.fetchone()[0])
        if fct_reg:
            cur.execute("SELECT count(*), count(distinct transaction_id) FROM gold.fct_canteen_transactions")
            row = cur.fetchone()
            out["gold_fct_rows"] = int(row[0])
            out["gold_distinct_txn_ids"] = int(row[1])
        if agg_reg:
            cur.execute("SELECT count(*) FROM gold.agg_daily_stall_revenue")
            out["gold_agg_rows"] = int(cur.fetchone()[0])
        cur.close()
        return out
    finally:
        conn.close()


def _is_fullstack_run_valid(
    run_dir: Path,
    expected_dataset_checksum: str,
    expected_fault_seed: int,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    manifest_path = run_dir / "run_manifest.json"
    if not manifest_path.exists():
        return False, None, "missing_manifest"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, None, f"corrupt_manifest:{exc}"

    if manifest.get("execution_mode") != "fullstack":
        return False, None, "mode_mismatch"
    if manifest.get("dataset_checksum") != expected_dataset_checksum:
        return False, None, "dataset_checksum_mismatch"
    if manifest.get("fault_injection_seed") != expected_fault_seed:
        return False, None, "fault_seed_mismatch"
    if manifest.get("execution_status") != "COMPLETED":
        return False, None, f"status={manifest.get('execution_status')}"
    if not (manifest.get("conservation_valid") and manifest.get("evaluation_valid")):
        return False, None, "evaluation_invalid"

    for fname in FULLSTACK_RUN_ARTIFACTS:
        if not (run_dir / fname).exists():
            return False, None, f"missing:{fname}"

    try:
        res = json.loads((run_dir / "experiment_result.json").read_text(encoding="utf-8"))
    except Exception as exc:
        return False, None, f"corrupt_result:{exc}"
    return True, res, "completed_verified"


def _download_minio_json(s3_client, key: str) -> Any:
    resp = s3_client.get_object(Bucket=MINIO_BUCKET, Key=key)
    return json.loads(resp["Body"].read().decode("utf-8"))


def _trigger_and_poll_dag(
    env_map: Dict[str, str],
    dag_run_id: str,
    conf: Dict[str, Any],
    timeout_seconds: int = 420,
    poll_interval: float = 3.0,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    token = _get_airflow_token(env_map)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    trigger_body = {
        "dag_run_id": dag_run_id,
        "logical_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "conf": conf,
    }
    resp = requests.post(
        f"{AIRFLOW_BASE_URL}/api/v2/dags/{DAG_ID}/dagRuns",
        headers=headers,
        json=trigger_body,
        timeout=20,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Failed triggering DAG run '{dag_run_id}' ({resp.status_code}): {resp.text}")

    deadline = time.monotonic() + timeout_seconds
    dag_run_obj: Dict[str, Any] = resp.json()
    while time.monotonic() < deadline:
        time.sleep(poll_interval)
        r_poll = requests.get(
            f"{AIRFLOW_BASE_URL}/api/v2/dags/{DAG_ID}/dagRuns/{dag_run_id}",
            headers=headers,
            timeout=15,
        )
        if r_poll.status_code == 401:
            token = _get_airflow_token(env_map)
            headers["Authorization"] = f"Bearer {token}"
            r_poll = requests.get(
                f"{AIRFLOW_BASE_URL}/api/v2/dags/{DAG_ID}/dagRuns/{dag_run_id}",
                headers=headers,
                timeout=15,
            )
        if r_poll.status_code != 200:
            raise RuntimeError(f"Polling DAG run failed ({r_poll.status_code}): {r_poll.text}")
        dag_run_obj = r_poll.json()
        state = str(dag_run_obj.get("state", "")).lower()
        if state in ("success", "failed"):
            r_tis = requests.get(
                f"{AIRFLOW_BASE_URL}/api/v2/dags/{DAG_ID}/dagRuns/{dag_run_id}/taskInstances",
                headers=headers,
                timeout=15,
            )
            task_instances = r_tis.json().get("task_instances", []) if r_tis.status_code == 200 else []
            return dag_run_obj, task_instances

    raise TimeoutError(f"Timed out waiting for DAG run '{dag_run_id}' after {timeout_seconds}s")


def _export_fullstack_tables_and_comparison(
    group_id: str,
    group_out_dir: Path,
    run_manifests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    validation_baseline_csv: Optional[Path] = None,
) -> Dict[str, str]:
    """Export fullstack_run_summary.{csv,json} and fullstack_comparison.csv."""
    fs_json_path = group_out_dir / "fullstack_run_summary.json"
    fs_csv_path = group_out_dir / "fullstack_run_summary.csv"
    comp_csv_path = group_out_dir / "fullstack_comparison.csv"

    summary_rows: List[Dict[str, Any]] = []
    manifest_by_batch = {m["batch_id"]: m for m in run_manifests}

    for res in results:
        b_id = res["batch_id"]
        man = manifest_by_batch.get(b_id, {})
        fs_ev = man.get("fullstack_evidence_summary", {})
        rec_eval = res["ground_truth_comparison"]["record_level_evaluation"]
        cm = rec_eval["confusion_matrix"]
        met = rec_eval["metrics"]
        ds_recon = res["dataset_level_reconciliation"]

        summary_rows.append({
            "experiment_id": res["experiment_id"],
            "group_id": group_id,
            "scenario_id": res["scenario_id"],
            "run_number": res["run_number"],
            "batch_id": b_id,
            "airflow_dag_run_id": fs_ev.get("dag_run_id"),
            "airflow_state": fs_ev.get("airflow_state"),
            "airflow_duration_seconds": fs_ev.get("airflow_duration_seconds"),
            "branch_decision": res["execution_status"]["branch_decision"],
            "pipeline_status": res["execution_status"]["pipeline_status"],
            "input_records": res["input_records"],
            "valid_records": res["valid_records"],
            "invalid_records": res["invalid_records"],
            "quarantine_rate_percent": res["quarantine_rate_percent"],
            "tp": cm["true_positives"],
            "fp": cm["false_positives"],
            "tn": cm["true_negatives"],
            "fn": cm["false_negatives"],
            "precision": "N/A" if met["precision"] is None else met["precision"],
            "recall": "N/A" if met["recall"] is None else met["recall"],
            "f1_score": "N/A" if met["f1_score"] is None else met["f1_score"],
            "classifier_accuracy": met["accuracy"],
            "completeness_rate": ds_recon["completeness_rate"],
            "evaluation_valid": res["execution_status"]["evaluation_valid"],
            "conservation_valid": rec_eval["conservation_valid"],
            "bronze_delta_commit": fs_ev.get("latest_bronze_commit"),
            "silver_delta_commit": fs_ev.get("latest_silver_commit"),
            "postgres_staging_batch_rows": fs_ev.get("postgres_staging_batch_rows"),
            "postgres_gold_fct_rows": fs_ev.get("postgres_gold_fct_rows"),
            "dbt_test_pass": fs_ev.get("dbt_test_pass"),
            "dbt_test_fail": fs_ev.get("dbt_test_fail"),
            "webhook_alert_delivered": fs_ev.get("webhook_alert_delivered"),
            "production_warehouse_db_rows": fs_ev.get("production_warehouse_db_rows"),
        })

    fs_json_path.write_text(json.dumps(summary_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    if summary_rows:
        with open(fs_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)
    else:
        fs_csv_path.write_text("", encoding="utf-8")

    # Build Validation-Boundary vs Full-Stack comparison per scenario if local baseline exists
    eff_local_csv = validation_baseline_csv or (PROJECT_ROOT / "experiments" / "results" / group_id / "experiment_summary.csv")
    if eff_local_csv.exists() and summary_rows:
        local_by_scn: Dict[str, List[Dict[str, str]]] = {}
        with open(eff_local_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                local_by_scn.setdefault(row["scenario_id"], []).append(row)

        fs_by_scn: Dict[str, List[Dict[str, Any]]] = {}
        for row in summary_rows:
            fs_by_scn.setdefault(row["scenario_id"], []).append(row)

        def _mean_str(vals: List[Optional[float]]) -> Any:
            clean = [v for v in vals if v is not None]
            return round(statistics.fmean(clean), 4) if clean else "N/A"

        def _parse_opt(raw: Any) -> Optional[float]:
            if raw in (None, "", "N/A"):
                return None
            return float(raw)

        comp_rows: List[Dict[str, Any]] = []
        for scn_id in ("SCN-E0-BASE", "SCN-E1-ACC", "SCN-E2-COMP", "SCN-E3-CONS", "SCN-E4-TIME"):
            l_rows = local_by_scn.get(scn_id, [])
            f_rows = fs_by_scn.get(scn_id, [])
            if not f_rows:
                continue
            l_valid_m = _mean_str([_parse_opt(r.get("valid_records")) for r in l_rows])
            f_valid_m = _mean_str([_parse_opt(r.get("valid_records")) for r in f_rows])
            l_rec_m = _mean_str([_parse_opt(r.get("recall")) for r in l_rows])
            f_rec_m = _mean_str([_parse_opt(r.get("recall")) for r in f_rows])
            l_comp_m = _mean_str([_parse_opt(r.get("completeness_rate")) for r in l_rows])
            f_comp_m = _mean_str([_parse_opt(r.get("completeness_rate")) for r in f_rows])
            f_dur_m = _mean_str([_parse_opt(r.get("airflow_duration_seconds")) for r in f_rows])
            l_dur_m = _mean_str([_parse_opt(r.get("processing_duration_seconds")) for r in l_rows])
            comp_rows.append({
                "group_id": group_id,
                "scenario_id": scn_id,
                "local_runs": len(l_rows),
                "fullstack_runs": len(f_rows),
                "local_valid_records_mean": l_valid_m,
                "fullstack_valid_records_mean": f_valid_m,
                "local_recall_mean": l_rec_m,
                "fullstack_recall_mean": f_rec_m,
                "local_completeness_mean": l_comp_m,
                "fullstack_completeness_mean": f_comp_m,
                "detection_identical": (l_valid_m == f_valid_m and l_rec_m == f_rec_m and l_comp_m == f_comp_m),
                "local_duration_sec_mean": l_dur_m,
                "fullstack_airflow_duration_sec_mean": f_dur_m,
                "fullstack_gold_rows_mean": _mean_str([_parse_opt(r.get("postgres_gold_fct_rows")) for r in f_rows]),
                "fullstack_branches": "|".join(sorted({str(r["branch_decision"]) for r in f_rows})),
            })

        with open(comp_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
            writer.writeheader()
            writer.writerows(comp_rows)

    return {
        "fullstack_run_summary_json": str(fs_json_path),
        "fullstack_run_summary_csv": str(fs_csv_path),
        "fullstack_comparison_csv": str(comp_csv_path) if comp_csv_path.exists() else "",
    }


def _write_sha256_manifest(group_out_dir: Path) -> Path:
    sha_path = group_out_dir / "fullstack_artifacts.sha256"
    lines: List[str] = []
    for p in sorted(group_out_dir.rglob("*")):
        if p.is_file() and p.name != sha_path.name:
            rel = p.relative_to(group_out_dir).as_posix()
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"{h}  {rel}")
    sha_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sha_path


def run_fullstack_matrix(
    group_id: str,
    dataset_path: Path,
    scenario: str = "ALL",
    repetitions: int = 5,
    output_root: Path = PROJECT_ROOT / "experiments" / "results_fullstack",
    namespace_prefix: str = "experiments/fullstack",
    manifest_path: Optional[Path] = None,
    dataset_id: Optional[str] = None,
    generation_seed: Optional[int] = None,
    reference_time: Optional[str] = None,
    resume: bool = False,
    force: bool = False,
    dry_run: bool = False,
    dag_timeout_seconds: int = 420,
    member_id: Optional[str] = None,
    machine_id: Optional[str] = None,
    run_numbers: Optional[List[int]] = None,
    use_allocation: bool = False,
    allocation_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute serialized E0-E4 x R full-stack runs via live Airflow, Spark, MinIO, dbt, Postgres."""
    resolved_out_root = output_root.resolve()
    for forbidden_name in ("pilot_results", "results"):
        forbidden_dir = (PROJECT_ROOT / "experiments" / forbidden_name).resolve()
        if resolved_out_root == forbidden_dir or forbidden_dir in resolved_out_root.parents:
            raise ValueError(
                f"Forbidden output_root '{resolved_out_root}': cannot write full-stack artifacts into '{forbidden_dir}'."
            )

    ds_manifest = _discover_dataset_manifest(dataset_path, group_id, manifest_path)
    exp_raw_sha = ds_manifest.get("raw_file_sha256") if ds_manifest else None
    exp_canon_sha = ds_manifest.get("output_checksum") or ds_manifest.get("canonical_records_sha256") if ds_manifest else None
    baseline_records, raw_sha_before, canon_sha_before = _verify_dataset_integrity(
        dataset_path, expected_raw_sha256=exp_raw_sha, expected_canon_sha256=exp_canon_sha
    )

    eff_dataset_id = dataset_id or (ds_manifest.get("dataset_id") if ds_manifest else f"DS-{group_id}")
    eff_gen_seed = generation_seed if generation_seed is not None else (ds_manifest.get("generation_seed") if ds_manifest else 202601)
    eff_ref_time, ref_time_basis = _derive_reference_time(baseline_records, explicit_ref_time=reference_time)

    core_runs = build_run_configs_for_group(group_id)
    if scenario != "ALL":
        target_scn_id = SCENARIO_CODE_MAP[scenario]
        core_runs = [r for r in core_runs if r.scenario_id == target_scn_id]
    core_runs = [r for r in core_runs if r.run_number <= repetitions]

    from experiments.multi_env import build_environment_identity, compute_matrix_checksum, resolve_member_run_filter

    alloc_map, explicit_nums = resolve_member_run_filter(
        member_id=member_id,
        mode="fullstack",
        use_standard_allocation=use_allocation,
        allocation_file=allocation_file,
        run_numbers=run_numbers,
    )
    if alloc_map is not None:
        core_runs = [r for r in core_runs if r.run_number in alloc_map.get(r.scenario_id, set())]
    if explicit_nums is not None:
        core_runs = [r for r in core_runs if r.run_number in explicit_nums]
    matrix_sha = compute_matrix_checksum()

    bound_runs: List[ExperimentRunConfig] = []
    for cfg in core_runs:
        updated_profile = replace(cfg.fault_profile, batch_reference_time=eff_ref_time)
        bound_runs.append(
            replace(
                cfg,
                dataset_id=eff_dataset_id,
                dataset_source=str(dataset_path),
                dataset_sources=[str(dataset_path)],
                target_volume=len(baseline_records),
                batch_id=f"FS-{cfg.batch_id}",
                fault_profile=updated_profile,
            )
        )

    if dry_run:
        return {
            "dry_run": True,
            "mode": "fullstack",
            "group_id": group_id,
            "dataset_id": eff_dataset_id,
            "dataset_canonical_sha256": canon_sha_before,
            "reference_time": eff_ref_time,
            "planned_runs_count": len(bound_runs),
            "namespace_prefix": namespace_prefix,
            "experiment_db": EXPERIMENT_DB_NAME,
        }

    env_map = _load_dotenv_map()
    s3_client = _get_host_s3_client(env_map)

    # Verify production warehouse_db baseline row count before any fullstack run
    prod_db_before = _query_postgres_counts("warehouse_db", env_map)

    group_out_dir = resolved_out_root / group_id
    group_out_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    run_manifests: List[Dict[str, Any]] = []
    run_status_records: List[Dict[str, Any]] = []
    failed_runs: List[str] = []

    for cfg in bound_runs:
        _verify_dataset_integrity(
            dataset_path, expected_raw_sha256=raw_sha_before, expected_canon_sha256=canon_sha_before
        )
        run_dir = group_out_dir / cfg.scenario_id / f"run_{cfg.run_number:02d}"
        run_dir.mkdir(parents=True, exist_ok=True)

        ok_prev, prev_res, _ = _is_fullstack_run_valid(
            run_dir, expected_dataset_checksum=canon_sha_before, expected_fault_seed=cfg.seed
        )
        if ok_prev and resume:
            prev_manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
            results.append(prev_res)
            run_manifests.append(prev_manifest)
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": "SKIPPED_ALREADY_COMPLETED",
                "run_dir": str(run_dir),
            })
            continue

        if (run_dir / "run_manifest.json").exists() and not resume and not force:
            raise FileExistsError(
                f"Full-stack run directory already contains completed manifest: {run_dir}. Pass --resume or --force."
            )

        run_started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        log_lines = [
            f"[{run_started_utc}] START FULLSTACK group={cfg.group_id} scenario={cfg.scenario_id} run={cfg.run_number} batch_id={cfg.batch_id}",
            f"  dataset_id={cfg.dataset_id} canon_sha256={canon_sha_before}",
            f"  fault_seed={cfg.seed} reference_time={eff_ref_time}",
        ]

        try:
            # 1. Fault Injection (identical deterministic logic to Task 8.4.2; GT kept isolated!)
            if cfg.scenario_id == "SCN-E0-BASE":
                injected_payload = deepcopy(baseline_records)
                ref_dt = datetime.fromisoformat(eff_ref_time.replace("Z", "+00:00"))
                gt_manifest = generate_baseline_ground_truth(
                    baseline_records, dataset_id=cfg.dataset_id, reference_time=ref_dt
                )
                gt_manifest["experiment_id"] = cfg.experiment_id
                gt_manifest["seed"] = cfg.seed
                gt_manifest["fault_profile_snapshot"] = cfg.fault_profile.__dict__ if hasattr(cfg.fault_profile, "__dict__") else {}
            else:
                injected_payload, gt_manifest = inject_faults(
                    baseline_records=deepcopy(baseline_records),
                    profile=cfg.fault_profile,
                    seed=cfg.seed,
                    experiment_id=cfg.experiment_id,
                    dataset_id=cfg.dataset_id,
                )

            # Assert no ground-truth leakage before uploading to MinIO
            for rec in injected_payload:
                for forbidden_gt_key in ("fault_type", "expected_valid", "injection_id"):
                    if forbidden_gt_key in rec:
                        raise AssertionError(f"Ground truth key '{forbidden_gt_key}' leaked into input payload!")

            (run_dir / "ground_truth_manifest.json").write_text(
                json.dumps(gt_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            (run_dir / "injected_dataset.json").write_text(
                json.dumps(injected_payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            # 2. Upload isolated injected input to MinIO
            ns = f"{namespace_prefix.strip('/')}/{cfg.group_id}/{cfg.scenario_id}/run_{cfg.run_number:02d}"
            input_s3_key = f"{ns}/input/{cfg.batch_id}_input.json"
            s3_client.put_object(
                Bucket=MINIO_BUCKET,
                Key=input_s3_key,
                Body=json.dumps(injected_payload, indent=2, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json",
            )
            log_lines.append(f"  uploaded_input_minio=s3://{MINIO_BUCKET}/{input_s3_key} records={len(injected_payload)}")

            # 3. Trigger & Poll Airflow DAG via API v2
            dag_run_id = f"fs_{cfg.group_id}_{cfg.scenario_id}_r{cfg.run_number:02d}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}"
            dag_conf = {
                "experiment_id": cfg.experiment_id,
                "group_id": cfg.group_id,
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "input_path": f"s3://{MINIO_BUCKET}/{input_s3_key}",
                "csv_limit": -1,
                "rest_limit": 0,
                "kafka_max_records": 0,
                "validation_mode": "baseline",
                "max_error_rate_percent": 10.0,
                "output_namespace": ns,
                "db_name": EXPERIMENT_DB_NAME,
                "reset_experiment_db": True,
            }
            print(f"[FULLSTACK RUN] {cfg.scenario_id} run_{cfg.run_number:02d} triggering Airflow ({dag_run_id})...", flush=True)
            dag_run_obj, task_instances = _trigger_and_poll_dag(
                env_map=env_map,
                dag_run_id=dag_run_id,
                conf=dag_conf,
                timeout_seconds=dag_timeout_seconds,
            )

            airflow_state = str(dag_run_obj.get("state", "unknown")).lower()
            ti_summary = {
                ti["task_id"]: {
                    "state": ti.get("state"),
                    "duration": ti.get("duration"),
                    "try_number": ti.get("try_number"),
                }
                for ti in task_instances
            }
            dag_start = dag_run_obj.get("start_date")
            dag_end = dag_run_obj.get("end_date")
            airflow_dur: Optional[float] = None
            if dag_start and dag_end:
                dt0 = datetime.fromisoformat(str(dag_start).replace("Z", "+00:00"))
                dt1 = datetime.fromisoformat(str(dag_end).replace("Z", "+00:00"))
                airflow_dur = round((dt1 - dt0).total_seconds(), 3)

            log_lines.append(f"  airflow_dag_run_id={dag_run_id} state={airflow_state} duration_sec={airflow_dur}")

            # 4. Fetch actual MinIO validated / quarantine / pipeline metrics outputs
            valid_key = f"{ns}/raw/validated/{cfg.batch_id}_valid.json"
            quar_key = f"{ns}/quarantine/invalid_transactions/{cfg.batch_id}_quarantined.json"
            metrics_key = f"{ns}/metrics/{cfg.batch_id}_metrics.json"
            alert_key = f"{ns}/metrics/{cfg.batch_id}_alert.json"
            dbt_test_key = f"{ns}/metrics/{cfg.batch_id}_dbt_test.json"

            valid_records = _download_minio_json(s3_client, valid_key)
            quarantined_records = _download_minio_json(s3_client, quar_key)
            try:
                pipeline_metrics = _download_minio_json(s3_client, metrics_key)
            except Exception:
                pipeline_metrics = {}
            try:
                alert_evidence = _download_minio_json(s3_client, alert_key)
            except Exception:
                alert_evidence = None
            try:
                dbt_test_evidence = _download_minio_json(s3_client, dbt_test_key)
            except Exception:
                dbt_test_evidence = None
            print(
                f"[FULLSTACK DONE] {cfg.scenario_id} run_{cfg.run_number:02d} airflow_state={airflow_state} "
                f"dur={airflow_dur}s valid={len(valid_records)} quar={len(quarantined_records)}",
                flush=True,
            )

            (run_dir / "valid_output.json").write_text(
                json.dumps(valid_records, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            (run_dir / "quarantine_output.json").write_text(
                json.dumps(quarantined_records, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            # 5. Inspect Warehouse Postgres (isolated + prod invariant)
            exp_pg = _query_postgres_counts(EXPERIMENT_DB_NAME, env_map, batch_id=cfg.batch_id)
            prod_pg_now = _query_postgres_counts("warehouse_db", env_map)
            if prod_pg_now["gold_fct_rows"] != prod_db_before["gold_fct_rows"]:
                raise RuntimeError(
                    f"PRODUCTION WAREHOUSE CONTAMINATION: warehouse_db gold rows changed "
                    f"{prod_db_before['gold_fct_rows']} -> {prod_pg_now['gold_fct_rows']}"
                )

            # 6. Independent Ground Truth Evaluation on ACTUAL full-stack container validator output
            gt_comp = compare_against_ground_truth(
                input_records=injected_payload,
                valid_records=valid_records,
                quarantined_records=quarantined_records,
                manifest=gt_manifest,
            )
            rec_eval = gt_comp["record_level_evaluation"]
            ds_recon = gt_comp["dataset_level_reconciliation"]

            branch_decision = pipeline_metrics.get("branch_decision", "UNKNOWN")
            pipeline_status = pipeline_metrics.get("pipeline_result", "UNKNOWN")
            if airflow_state != "success":
                # Keep run record but note failed downstream state honestly
                exec_status = "FAILED"
                pipeline_status = "FAILED"
            else:
                exec_status = "COMPLETED"

            gold_rows_for_run = exp_pg["gold_fct_rows"] if (branch_decision == "VALID" and airflow_state == "success") else 0
            dbt_summary = (dbt_test_evidence or {}).get("summary") or pipeline_metrics.get("dbt_test_summary") or {}

            pipeline_evidence = {
                "batch_id": cfg.batch_id,
                "output_namespace": ns,
                "dag_id": DAG_ID,
                "dag_run_id": dag_run_id,
                "airflow_state": airflow_state,
                "airflow_duration_seconds": airflow_dur,
                "task_instances": ti_summary,
                "minio_paths": {
                    "input": f"s3://{MINIO_BUCKET}/{input_s3_key}",
                    "valid": f"s3://{MINIO_BUCKET}/{valid_key}",
                    "quarantine": f"s3://{MINIO_BUCKET}/{quar_key}",
                    "metrics": f"s3://{MINIO_BUCKET}/{metrics_key}",
                    "bronze_delta": f"s3a://{MINIO_BUCKET}/{ns}/delta/bronze_canteen_transactions",
                    "silver_delta": f"s3a://{MINIO_BUCKET}/{ns}/delta/silver_canteen_transactions",
                },
                "latest_bronze_commit": pipeline_metrics.get("latest_bronze_commit"),
                "latest_silver_commit": pipeline_metrics.get("latest_silver_commit"),
                "spark_steps": pipeline_metrics.get("spark_steps", []),
                "dbt_test_evidence": dbt_test_evidence,
                "webhook_alert_evidence": alert_evidence,
                "postgres_experiment_db": exp_pg,
                "postgres_production_db_verified_unchanged": prod_pg_now,
            }
            (run_dir / "fullstack_pipeline_evidence.json").write_text(
                json.dumps(pipeline_evidence, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            eval_valid = bool(gt_comp["evaluation_valid"])
            cons_valid = bool(rec_eval["conservation_valid"])
            run_ended_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

            result_obj = {
                "experiment_id": cfg.experiment_id,
                "group_id": cfg.group_id,
                "scenario_id": cfg.scenario_id,
                "scenario_type": cfg.scenario_type,
                "dataset_id": cfg.dataset_id,
                "run_number": cfg.run_number,
                "seed": cfg.seed,
                "batch_id": cfg.batch_id,
                "input_checksum_sha256": canon_sha_before,
                "injected_payload_checksum_sha256": compute_canonical_sha256(injected_payload),
                "fault_profile": gt_manifest.get("fault_profile_snapshot"),
                "execution_started_at": run_started_utc,
                "execution_completed_at": run_ended_utc,
                "output_locations": {
                    "input_dataset": str(dataset_path),
                    "ground_truth_manifest": str(run_dir / "ground_truth_manifest.json"),
                    "injected_dataset": str(run_dir / "injected_dataset.json"),
                    "valid_output": str(run_dir / "valid_output.json"),
                    "quarantine_output": str(run_dir / "quarantine_output.json"),
                    "fullstack_pipeline_evidence": str(run_dir / "fullstack_pipeline_evidence.json"),
                    "result_json": str(run_dir / "experiment_result.json"),
                    "summary_csv": str(group_out_dir / "experiment_summary.csv"),
                },
                "input_records": len(injected_payload),
                "valid_records": len(valid_records),
                "invalid_records": len(quarantined_records),
                "quarantine_rate_percent": round((len(quarantined_records) / len(injected_payload)) * 100.0, 4)
                if injected_payload
                else 0.0,
                "processing_duration_seconds": airflow_dur or 0.0,
                "per_record_latency_ms": round(((airflow_dur or 0.0) * 1000.0) / len(injected_payload), 6)
                if injected_payload
                else None,
                "event_timestamps": _extract_event_timestamps(injected_payload),
                "timeliness_summary": _extract_timeliness_summary(gt_manifest),
                "execution_status": {
                    "branch_decision": branch_decision,
                    "pipeline_status": pipeline_status,
                    "evaluation_valid": eval_valid,
                    "evaluation_errors": gt_comp["evaluation_errors"],
                    "external_pipeline_logs": {
                        "execution_mode": "fullstack",
                        "live_fullstack_executed": True,
                        "airflow_dag_run_id": dag_run_id,
                        "airflow_state": airflow_state,
                        "generation_seed": eff_gen_seed,
                        "reference_time": eff_ref_time,
                    },
                },
                "ground_truth_comparison": gt_comp,
                "dataset_level_reconciliation": ds_recon,
            }
            env_identity = build_environment_identity(
                group_id=cfg.group_id,
                member_id=member_id,
                machine_id=machine_id,
                execution_mode="fullstack",
                scenario_id=cfg.scenario_id,
                repetition=cfg.run_number,
                dataset_checksum=canon_sha_before,
                execution_timestamp=run_started_utc,
                execution_status=exec_status,
                matrix_checksum=matrix_sha,
                execution_id=f"EXEC-{cfg.group_id}-FS-{cfg.scenario_id}-R{cfg.run_number:02d}-{(member_id or 'SELF').strip().upper()}-{dag_run_id}",
            )
            result_obj["environment_identity"] = env_identity
            (run_dir / "experiment_result.json").write_text(
                json.dumps(result_obj, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            run_manifest = {
                "experiment_id": cfg.experiment_id,
                "group_id": cfg.group_id,
                "dataset_id": eff_dataset_id,
                "dataset_checksum": canon_sha_before,
                "dataset_raw_sha256": raw_sha_before,
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "execution_mode": "fullstack",
                "environment_identity": env_identity,
                "output_namespace": ns,
                "generation_seed": eff_gen_seed,
                "fault_injection_seed": cfg.seed,
                "reference_time": eff_ref_time,
                "reference_time_basis": ref_time_basis,
                "start_time": run_started_utc,
                "end_time": run_ended_utc,
                "execution_status": exec_status,
                "input_record_count": len(injected_payload),
                "valid_record_count": len(valid_records),
                "quarantine_record_count": len(quarantined_records),
                "conservation_valid": cons_valid,
                "evaluation_valid": eval_valid,
                "fullstack_evidence_summary": {
                    "dag_run_id": dag_run_id,
                    "airflow_state": airflow_state,
                    "airflow_duration_seconds": airflow_dur,
                    "latest_bronze_commit": pipeline_metrics.get("latest_bronze_commit"),
                    "latest_silver_commit": pipeline_metrics.get("latest_silver_commit"),
                    "postgres_staging_batch_rows": exp_pg["staging_batch_rows"],
                    "postgres_gold_fct_rows": gold_rows_for_run,
                    "dbt_test_pass": dbt_summary.get("pass"),
                    "dbt_test_fail": dbt_summary.get("fail"),
                    "webhook_alert_delivered": (alert_evidence or {}).get("alert_delivered"),
                    "production_warehouse_db_rows": prod_pg_now["gold_fct_rows"],
                },
            }
            (run_dir / "run_manifest.json").write_text(
                json.dumps(run_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            log_lines.append(
                f"  branch={branch_decision} valid={len(valid_records)} quar={len(quarantined_records)} "
                f"stg_batch={exp_pg['staging_batch_rows']} gold={gold_rows_for_run} conservation={cons_valid}"
            )
            log_lines.append(f"[{run_ended_utc}] END {exec_status}")
            (run_dir / "execution_log.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

            results.append(result_obj)
            run_manifests.append(run_manifest)
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": exec_status,
                "branch_decision": branch_decision,
                "dag_run_id": dag_run_id,
                "run_dir": str(run_dir),
            })
            if exec_status != "COMPLETED":
                failed_runs.append(f"{cfg.scenario_id}/run_{cfg.run_number:02d}")

        except Exception as exc:
            run_ended_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            log_lines.append(f"[{run_ended_utc}] ERROR: {exc}")
            (run_dir / "execution_log.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
            fail_manifest = {
                "experiment_id": cfg.experiment_id,
                "group_id": cfg.group_id,
                "dataset_id": eff_dataset_id,
                "dataset_checksum": canon_sha_before,
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "execution_mode": "fullstack",
                "generation_seed": eff_gen_seed,
                "fault_injection_seed": cfg.seed,
                "start_time": run_started_utc,
                "end_time": run_ended_utc,
                "execution_status": "FAILED",
                "error_message": str(exc),
                "conservation_valid": False,
                "evaluation_valid": False,
            }
            (run_dir / "run_manifest.json").write_text(
                json.dumps(fail_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            failed_runs.append(f"{cfg.scenario_id}/run_{cfg.run_number:02d}")
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": "FAILED",
                "error": str(exc),
                "run_dir": str(run_dir),
            })

    _, raw_sha_after, canon_sha_after = _verify_dataset_integrity(
        dataset_path, expected_raw_sha256=raw_sha_before, expected_canon_sha256=canon_sha_before
    )
    prod_db_after = _query_postgres_counts("warehouse_db", env_map)

    if results:
        export_experiment_results(results, group_out_dir)

    extra_exports = _export_fullstack_tables_and_comparison(
        group_id=group_id,
        group_out_dir=group_out_dir,
        run_manifests=run_manifests,
        results=results,
    )

    exec_manifest = {
        "group_id": group_id,
        "dataset_id": eff_dataset_id,
        "dataset_path": str(dataset_path),
        "dataset_canonical_sha256_before": canon_sha_before,
        "dataset_canonical_sha256_after": canon_sha_after,
        "dataset_immutability_verified": (raw_sha_before == raw_sha_after and canon_sha_before == canon_sha_after),
        "production_warehouse_db_before": prod_db_before,
        "production_warehouse_db_after": prod_db_after,
        "production_db_untouched": (prod_db_before["gold_fct_rows"] == prod_db_after["gold_fct_rows"]),
        "generation_seed": eff_gen_seed,
        "reference_time": eff_ref_time,
        "execution_mode": "fullstack",
        "namespace_prefix": namespace_prefix,
        "planned_runs": len(bound_runs),
        "completed_runs": sum(1 for s in run_status_records if s["status"] in ("COMPLETED", "SKIPPED_ALREADY_COMPLETED")),
        "failed_runs_count": len(failed_runs),
        "failed_runs": failed_runs,
        "overall_status": "COMPLETED" if len(failed_runs) == 0 and len(run_status_records) == len(bound_runs) else "PARTIAL_FAILED",
        "runs": run_status_records,
        "export_files": {
            "experiment_results_json": str(group_out_dir / "experiment_results.json"),
            "experiment_summary_csv": str(group_out_dir / "experiment_summary.csv"),
            **extra_exports,
        },
        "sha256_manifest": str(group_out_dir / "fullstack_artifacts.sha256"),
    }
    exec_manifest_path = group_out_dir / "fullstack_execution_manifest.json"
    exec_manifest_path.write_text(json.dumps(exec_manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    _write_sha256_manifest(group_out_dir)
    return exec_manifest


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CampusFlow Full-Stack Experiment Runner (Airflow/Spark/MinIO/dbt/Postgres)")
    parser.add_argument("--group-id", required=True, choices=[f"GRP-0{i}" for i in range(1, 8)])
    parser.add_argument("--dataset-path", required=True, type=Path)
    parser.add_argument("--manifest-path", default=None, type=Path)
    parser.add_argument("--scenario", default="ALL", choices=["ALL", "E0", "E1", "E2", "E3", "E4"])
    parser.add_argument("--repetitions", default=5, type=int, choices=[1, 2, 3, 4, 5])
    parser.add_argument("--output-root", default=PROJECT_ROOT / "experiments" / "results_fullstack", type=Path)
    parser.add_argument("--namespace-prefix", default="experiments/fullstack")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout-seconds", default=420, type=int)
    parser.add_argument("--member-id", default=None)
    parser.add_argument("--machine-id", default=None)
    parser.add_argument("--run-numbers", default=None)
    parser.add_argument("--use-allocation", action="store_true")
    parser.add_argument("--allocation-file", default=None, type=Path)
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    parsed_run_nums = (
        [int(tok.strip()) for tok in str(args.run_numbers).split(",") if tok.strip()]
        if args.run_numbers
        else None
    )
    try:
        summary = run_fullstack_matrix(
            group_id=args.group_id,
            dataset_path=args.dataset_path,
            scenario=args.scenario,
            repetitions=args.repetitions,
            output_root=args.output_root,
            namespace_prefix=args.namespace_prefix,
            manifest_path=args.manifest_path,
            resume=args.resume,
            force=args.force,
            dry_run=args.dry_run,
            dag_timeout_seconds=args.timeout_seconds,
            member_id=args.member_id,
            machine_id=args.machine_id,
            run_numbers=parsed_run_nums,
            use_allocation=args.use_allocation,
            allocation_file=args.allocation_file,
        )
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"[DRY-RUN FULLSTACK] Group={summary['group_id']} Planned={summary['planned_runs_count']} DB={summary['experiment_db']}")
        return 0

    print(
        f"[FULLSTACK {summary['overall_status']}] Group={summary['group_id']} Completed={summary['completed_runs']}/{summary['planned_runs']} "
        f"Failed={summary['failed_runs_count']} ProdDBUntouched={summary['production_db_untouched']}"
    )
    print(f"  Summary CSV  : {summary['export_files']['fullstack_run_summary_csv']}")
    print(f"  Manifest JSON: {summary['export_files']['experiment_results_json']}")
    return 0 if summary["overall_status"] == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(main())
