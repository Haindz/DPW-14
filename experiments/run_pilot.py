#!/usr/bin/env python3
"""Controlled Pilot Runner for CampusFlow Task 8.2 (GRP-01, 5 Core Scenarios, Run 1).

Executes Pre-flight Validation and E4 Time Semantics Check prior to running the
5 core conditions sequentially via the local validation boundary (`BatchValidator`),
preserving all canonical 15-field contracts and shared Docker infrastructure state.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments import EXISTING_DATASETS, compute_canonical_sha256, load_dataset_records
from experiments.collector import collect_validation_experiment_result, export_experiment_results
from experiments.config import build_run_configs_for_group
from experiments.fault_injector import inject_faults
from experiments.ground_truth import evaluate_record_against_rules

PILOT_SCENARIOS = (
    "SCN-E0-BASE",
    "SCN-E1-ACC",
    "SCN-E2-COMP",
    "SCN-E3-CONS",
    "SCN-E4-TIME",
)


def run_preflight_checks(group_id: str, output_dir: Path) -> Dict[str, Any]:
    """Execute Task 8.2 Section 2 Pre-flight Validation and E4 Special Check."""
    seed_path = EXISTING_DATASETS["seed_csv_l1"]
    if not seed_path.exists():
        raise FileNotFoundError(f"Baseline seed CSV missing: {seed_path}")

    raw_bytes = seed_path.read_bytes()
    raw_file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    baseline_records = load_dataset_records("seed_csv_l1")
    canonical_checksum = compute_canonical_sha256(baseline_records)

    if len(baseline_records) != 500:
        raise ValueError(f"Expected 500 baseline records, found {len(baseline_records)}")

    # Verify GRP-01 core configs
    core_configs = build_run_configs_for_group(group_id)
    pilot_configs = [
        cfg for cfg in core_configs
        if cfg.run_number == 1 and cfg.scenario_id in PILOT_SCENARIOS
    ]
    if len(pilot_configs) != 5:
        raise ValueError(f"Expected 5 core pilot configs for {group_id}, found {len(pilot_configs)}")

    # E4 Timeliness Special Check (must pass BEFORE E4 execution)
    e4_cfg = [c for c in pilot_configs if c.scenario_id == "SCN-E4-TIME"][0]
    e4_profile = e4_cfg.fault_profile
    if not e4_profile.batch_reference_time.endswith("Z"):
        raise ValueError("E4 batch_reference_time must use UTC ISO-8601 ('Z').")
    if e4_profile.max_staleness_seconds <= 0:
        raise ValueError("E4 max_staleness_seconds must be positive.")

    # Verify sample clean record timestamps share UTC basis
    non_utc_baseline = [r["transaction_id"] for r in baseline_records if not str(r.get("timestamp", "")).endswith("Z")]
    if non_utc_baseline:
        raise ValueError(f"Baseline contains non-UTC timestamps: {non_utc_baseline[:5]}")

    output_dir.mkdir(parents=True, exist_ok=True)

    return {
        "group_id": group_id,
        "seed_file": str(seed_path),
        "raw_file_sha256": raw_file_sha256,
        "canonical_records_sha256": canonical_checksum,
        "baseline_record_count": len(baseline_records),
        "unique_transaction_ids": len({r["transaction_id"] for r in baseline_records}),
        "pilot_scenarios": [c.scenario_id for c in pilot_configs],
        "pilot_seeds": {c.scenario_id: c.seed for c in pilot_configs},
        "e4_special_check": {
            "status": "VALID",
            "time_basis": "UTC (ISO-8601 Z)",
            "batch_reference_time": e4_profile.batch_reference_time,
            "max_staleness_seconds": e4_profile.max_staleness_seconds,
            "future_skew_hours": e4_profile.future_skew_hours,
            "staleness_hours": e4_profile.staleness_hours,
            "negative_lag_policy": "Distinguished as future_event (< -300s) or clock_skew ([-300s, 0s)); never classified as delayed arrival.",
            "delay_measurement_mode": "simulated_arrival_delay",
        },
        "output_dir": str(output_dir),
    }


def run_controlled_pilot(group_id: str = "GRP-01", output_dir: Path = PROJECT_ROOT / "experiments" / "pilot_results" / "GRP-01") -> Dict[str, Any]:
    """Run all 5 core scenarios once (run_number=1) sequentially for GRP-01."""
    preflight = run_preflight_checks(group_id=group_id, output_dir=output_dir)
    baseline_records = load_dataset_records("seed_csv_l1")

    core_configs = build_run_configs_for_group(group_id)
    cfg_by_scn = {
        c.scenario_id: c
        for c in core_configs
        if c.run_number == 1 and c.scenario_id in PILOT_SCENARIOS
    }

    artifacts_dir = output_dir / "artifacts"
    exports_dir = output_dir / "exports"

    results: List[Dict[str, Any]] = []
    manifest_summaries: Dict[str, Dict[str, Any]] = {}

    for scn_id in PILOT_SCENARIOS:
        cfg = cfg_by_scn[scn_id]
        injected_records, manifest = inject_faults(
            baseline_records=baseline_records,
            profile=cfg.fault_profile,
            seed=cfg.seed,
            experiment_id=cfg.experiment_id,
            dataset_id=cfg.dataset_id,
        )

        # Evaluate independent ground-truth rule coverage as diagnostic companion
        seen_ids = set()
        independent_invalid = 0
        for rec in injected_records:
            ev = evaluate_record_against_rules(rec, seen_txn_ids=seen_ids)
            if not ev["business_valid"]:
                independent_invalid += 1

        res = collect_validation_experiment_result(
            run_config=cfg,
            input_records=injected_records,
            manifest=manifest,
            pipeline_logs={
                "execution_mode": "local_batch_validator_boundary",
                "live_airflow_e2e_executed": False,
                "reason": "DAG hardcoded limits (50/50/100) and read-only shared infra constraint.",
            },
            artifacts_dir=artifacts_dir,
        )
        results.append(res)

        manifest_summaries[scn_id] = {
            "baseline_records_count": manifest["baseline_records_count"],
            "output_records_count": manifest["output_records_count"],
            "expected_valid_count": manifest["expected_valid_count"],
            "expected_invalid_count": manifest["expected_invalid_count"],
            "omitted_count": manifest["omitted_count"],
            "injected_by_dimension": manifest["injected_by_dimension"],
            "injected_by_type": manifest["injected_by_type"],
            "independent_evaluator_invalid_present": independent_invalid,
        }

    result_json_path, summary_csv_path = export_experiment_results(results, exports_dir)

    pilot_bundle = {
        "preflight": preflight,
        "manifest_summaries": manifest_summaries,
        "results": results,
        "export_files": {
            "result_json": str(result_json_path),
            "summary_csv": str(summary_csv_path),
        },
    }
    bundle_path = output_dir / "pilot_summary_bundle.json"
    with open(bundle_path, "w", encoding="utf-8") as f:
        json.dump(pilot_bundle, f, indent=2, ensure_ascii=False)

    return pilot_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description="Run CampusFlow Task 8.2 Controlled Pilot (GRP-01).")
    parser.add_argument("--group-id", default="GRP-01")
    parser.add_argument(
        "--output-dir",
        default=str(PROJECT_ROOT / "experiments" / "pilot_results" / "GRP-01"),
    )
    args = parser.parse_args()
    bundle = run_controlled_pilot(group_id=args.group_id, output_dir=Path(args.output_dir))
    print(f"Pilot completed for {args.group_id}. Scenarios: {len(bundle['results'])}")
    print(f"Summary JSON : {bundle['export_files']['result_json']}")
    print(f"Summary CSV  : {bundle['export_files']['summary_csv']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
