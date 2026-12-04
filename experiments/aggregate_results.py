"""Statistical Aggregation Engine for CampusFlow UAS Data Quality Experiments.

Validates per-run integrity (completion, evaluation_valid, conservation_valid,
artifact presence, identity, duplicates, dataset checksum consistency), computes
5-repetition summary statistics per scenario while preserving undefined (None/N/A)
metrics and separating validator classifier metrics from data quality dimension
observations, and supports cross-group aggregation (GRP-01..GRP-07) without
fabricating missing groups.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

EXPECTED_GROUPS: Tuple[str, ...] = tuple(f"GRP-0{i}" for i in range(1, 8))
EXPECTED_SCENARIOS: Tuple[str, ...] = (
    "SCN-E0-BASE",
    "SCN-E1-ACC",
    "SCN-E2-COMP",
    "SCN-E3-CONS",
    "SCN-E4-TIME",
)
SCENARIO_SHORT_CODE: Dict[str, str] = {
    "SCN-E0-BASE": "E0",
    "SCN-E1-ACC": "E1",
    "SCN-E2-COMP": "E2",
    "SCN-E3-CONS": "E3",
    "SCN-E4-TIME": "E4",
}
REQUIRED_RUN_ARTIFACTS: Tuple[str, ...] = (
    "run_manifest.json",
    "ground_truth_manifest.json",
    "injected_dataset.json",
    "valid_output.json",
    "quarantine_output.json",
    "experiment_result.json",
    "execution_log.txt",
)

STD_CONVENTION = "sample_std_ddof_1"


def compute_numeric_stats(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    """Compute count, mean, sample std (ddof=1), min, max, and median.

    Undefined values (None) are excluded cleanly; when zero valid values exist,
    all numeric summary fields stay None (never replaced with 0 or 1).
    """
    valid: List[float] = [
        float(v) for v in values
        if v is not None and not isinstance(v, bool)
    ]
    n = len(valid)
    if n == 0:
        return {
            "count": 0,
            "mean": None,
            "std": None,
            "min": None,
            "max": None,
            "median": None,
            "std_convention": STD_CONVENTION,
        }
    return {
        "count": n,
        "mean": round(statistics.fmean(valid), 6),
        "std": round(statistics.stdev(valid), 6) if n >= 2 else 0.0,
        "min": round(min(valid), 6),
        "max": round(max(valid), 6),
        "median": round(statistics.median(valid), 6),
        "std_convention": STD_CONVENTION,
    }


def _resolve_run_dir(group_dir: Path, run_record: Dict[str, Any]) -> Path:
    scn_id = str(run_record.get("scenario_id", ""))
    run_num = int(run_record.get("run_number", 0))
    local_dir = group_dir / scn_id / f"run_{run_num:02d}"
    if local_dir.exists():
        return local_dir
    out_locs = run_record.get("output_locations", {}) or {}
    res_json_loc = out_locs.get("result_json")
    if res_json_loc:
        p = Path(str(res_json_loc)).parent
        if p.exists():
            return p
    return local_dir


def validate_group_runs(
    group_dir: Path,
    expected_repetitions: int = 5,
    expected_scenarios: Sequence[str] = EXPECTED_SCENARIOS,
    verify_artifacts: bool = True,
) -> Dict[str, Any]:
    """Validate all runs in a group result directory before statistical aggregation."""
    group_id = group_dir.name
    results_json_path = group_dir / "experiment_results.json"
    summary_csv_path = group_dir / "experiment_summary.csv"
    group_exec_summary_path = group_dir / "group_execution_summary.json"

    if not results_json_path.exists():
        raise FileNotFoundError(f"Missing experiment_results.json in {group_dir}")

    raw_runs: List[Dict[str, Any]] = json.loads(results_json_path.read_text(encoding="utf-8"))
    if not isinstance(raw_runs, list):
        raise ValueError(f"experiment_results.json in {group_dir} must be a JSON list")

    # Baseline dataset identity & checksum across runs
    dataset_ids = {str(r.get("dataset_id")) for r in raw_runs if r.get("dataset_id")}
    checksums = {str(r.get("input_checksum_sha256")) for r in raw_runs if r.get("input_checksum_sha256")}
    group_exec_summary: Optional[Dict[str, Any]] = None
    expected_dataset_id: Optional[str] = None
    expected_checksum: Optional[str] = None

    if group_exec_summary_path.exists():
        group_exec_summary = json.loads(group_exec_summary_path.read_text(encoding="utf-8"))
        expected_dataset_id = group_exec_summary.get("dataset_id")
        expected_checksum = group_exec_summary.get("dataset_canonical_sha256_before") or group_exec_summary.get("dataset_raw_sha256_before")
        canon_before = group_exec_summary.get("dataset_canonical_sha256_before")
        canon_after = group_exec_summary.get("dataset_canonical_sha256_after")
        if canon_before and canon_after and canon_before != canon_after:
            expected_checksum = canon_before
    else:
        if dataset_ids:
            expected_dataset_id = Counter(str(r.get("dataset_id")) for r in raw_runs if r.get("dataset_id")).most_common(1)[0][0]
        if checksums:
            expected_checksum = Counter(
                str(r.get("input_checksum_sha256")) for r in raw_runs if r.get("input_checksum_sha256")
            ).most_common(1)[0][0]

    seen_keys: Dict[Tuple[str, int], str] = {}
    seen_batch_ids: set[str] = set()
    valid_runs: List[Dict[str, Any]] = []
    excluded_runs: List[Dict[str, Any]] = []

    for idx, rec in enumerate(raw_runs):
        reasons: List[str] = []
        rec_group = str(rec.get("group_id", ""))
        scn_id = str(rec.get("scenario_id", ""))
        run_num_raw = rec.get("run_number")
        batch_id = str(rec.get("batch_id", f"idx_{idx}"))

        try:
            run_num = int(run_num_raw)
        except (TypeError, ValueError):
            run_num = -1
            reasons.append(f"invalid_run_number:{run_num_raw!r}")

        if rec_group != group_id:
            reasons.append(f"group_id_mismatch:expected={group_id},got={rec_group}")

        rec_ds_id = rec.get("dataset_id")
        if expected_dataset_id:
            if rec_ds_id != expected_dataset_id:
                reasons.append(f"dataset_id_mismatch:expected={expected_dataset_id},got={rec_ds_id}")
        elif len(dataset_ids) > 1:
            reasons.append(f"inconsistent_dataset_ids:{sorted(dataset_ids)}")

        rec_chk = rec.get("input_checksum_sha256")
        if expected_checksum:
            if rec_chk != expected_checksum:
                reasons.append(f"checksum_mismatch:expected={expected_checksum},got={rec_chk}")
        elif len(checksums) > 1:
            reasons.append(f"inconsistent_input_checksums:{sorted(checksums)}")

        exec_status_block = rec.get("execution_status", {}) or {}
        if exec_status_block.get("evaluation_valid") is not True:
            reasons.append("evaluation_valid_is_not_true")

        gt_comp = rec.get("ground_truth_comparison", {}) or {}
        rec_eval = gt_comp.get("record_level_evaluation", {}) or {}
        if rec_eval.get("conservation_valid") is not True:
            reasons.append("conservation_valid_is_not_true")

        run_dir = _resolve_run_dir(group_dir, rec)
        manifest_path = run_dir / "run_manifest.json"
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest.get("execution_status") != "COMPLETED":
                    reasons.append(f"run_manifest_status={manifest.get('execution_status')}")
            except Exception as exc:
                reasons.append(f"corrupt_run_manifest:{exc}")
        elif verify_artifacts:
            reasons.append("missing_run_manifest.json")

        if verify_artifacts:
            missing_arts = [fn for fn in REQUIRED_RUN_ARTIFACTS if not (run_dir / fn).exists()]
            if missing_arts:
                reasons.append(f"missing_artifacts:{','.join(missing_arts)}")

        key = (scn_id, run_num)
        if key in seen_keys:
            reasons.append(f"duplicate_run_key:{scn_id}/run_{run_num:02d}")
        else:
            seen_keys[key] = batch_id

        if batch_id in seen_batch_ids:
            reasons.append(f"duplicate_batch_id:{batch_id}")
        else:
            seen_batch_ids.add(batch_id)

        if reasons:
            excluded_runs.append({
                "scenario_id": scn_id,
                "run_number": run_num_raw,
                "batch_id": batch_id,
                "reasons": reasons,
            })
        else:
            valid_runs.append(rec)

    # Check completeness against expected 5 scenarios x N repetitions
    valid_key_set = {(str(r["scenario_id"]), int(r["run_number"])) for r in valid_runs}
    missing_runs: List[str] = []
    for scn_id in expected_scenarios:
        for r_num in range(1, expected_repetitions + 1):
            if (scn_id, r_num) not in valid_key_set:
                missing_runs.append(f"{scn_id}/run_{r_num:02d}")

    source_files = [str(results_json_path)]
    if summary_csv_path.exists():
        source_files.append(str(summary_csv_path))
    if group_exec_summary_path.exists():
        source_files.append(str(group_exec_summary_path))

    if not excluded_runs and not missing_runs:
        val_status = "VALID_COMPLETE"
    elif valid_runs and not excluded_runs:
        val_status = "VALID_INCOMPLETE"
    elif valid_runs:
        val_status = "VALID_WITH_EXCLUSIONS"
    else:
        val_status = "INVALID"

    return {
        "group_id": group_id,
        "dataset_id": expected_dataset_id,
        "dataset_checksum_sha256": expected_checksum,
        "group_validation_status": val_status,
        "expected_runs_count": len(expected_scenarios) * expected_repetitions,
        "raw_runs_count": len(raw_runs),
        "valid_runs_count": len(valid_runs),
        "excluded_runs_count": len(excluded_runs),
        "missing_runs_count": len(missing_runs),
        "valid_runs": valid_runs,
        "excluded_runs": excluded_runs,
        "missing_runs": missing_runs,
        "source_files": source_files,
        "checksum_consistent": len(checksums) <= 1,
    }


def _extract_run_dq_and_validator_fields(run: Dict[str, Any]) -> Tuple[Dict[str, Optional[float]], Dict[str, Optional[float]]]:
    """Extract separated Data Quality Dimension observations and Validator Performance metrics."""
    rec_eval = run["ground_truth_comparison"]["record_level_evaluation"]
    cm = rec_eval["confusion_matrix"]
    met = rec_eval["metrics"]
    by_dim = rec_eval.get("by_dimension", {}) or {}
    ds_recon = run["dataset_level_reconciliation"]
    timeliness = run.get("timeliness_summary", {}) or {}

    input_cnt = int(run.get("input_records", 0))
    valid_cnt = int(run.get("valid_records", 0))
    expected_cnt = int(ds_recon.get("expected_count", 0))
    observed_cnt = int(ds_recon.get("observed_count", input_cnt))
    omission_cnt = int(ds_recon.get("omission_count", 0))

    e2_missing = int((by_dim.get("E2") or {}).get("total", 0))
    non_missing_rows = max(0, observed_cnt - e2_missing)
    content_comp = (non_missing_rows / observed_cnt) if observed_cnt > 0 else None
    eq7_comp = (non_missing_rows / expected_cnt) if expected_cnt > 0 else None
    valid_out_ratio = (valid_cnt / input_cnt) if input_cnt > 0 else None
    tn = int(cm.get("true_negatives", 0))
    post_quar_purity = (tn / valid_cnt) if valid_cnt > 0 else None

    dq_obs: Dict[str, Optional[float]] = {
        "completeness_rate": ds_recon.get("completeness_rate"),
        "content_completeness_ratio": round(content_comp, 6) if content_comp is not None else None,
        "eq7_completeness_ratio": round(eq7_comp, 6) if eq7_comp is not None else None,
        "omission_count": float(omission_cnt),
        "valid_output_ratio": round(valid_out_ratio, 6) if valid_out_ratio is not None else None,
        "post_quarantine_purity": round(post_quar_purity, 6) if post_quar_purity is not None else None,
        "sla_breach_count": float(timeliness["sla_breach_count"]) if "sla_breach_count" in timeliness else None,
    }

    val_perf: Dict[str, Optional[float]] = {
        "precision": met.get("precision"),
        "recall": met.get("recall"),
        "f1_score": met.get("f1_score"),
        # Explicitly renamed from metrics['accuracy'] to prevent conflation with Data Accuracy
        "confusion_matrix_accuracy": met.get("accuracy"),
        "specificity_tnr": met.get("specificity_tnr"),
        "false_positive_rate": met.get("false_positive_rate"),
        "detection_rate": met.get("detection_rate"),
        "quarantine_rate_percent": met.get("quarantine_rate_percent"),
        "processing_duration_seconds": run.get("processing_duration_seconds"),
        "per_record_latency_ms": run.get("per_record_latency_ms"),
    }
    return dq_obs, val_perf


def _compute_scenario_stats(runs: Sequence[Dict[str, Any]], expected_repetitions: int) -> Dict[str, Any]:
    dq_series: Dict[str, List[Optional[float]]] = {}
    val_series: Dict[str, List[Optional[float]]] = {}

    for run in runs:
        dq_obs, val_perf = _extract_run_dq_and_validator_fields(run)
        for k, v in dq_obs.items():
            dq_series.setdefault(k, []).append(v)
        for k, v in val_perf.items():
            val_series.setdefault(k, []).append(v)

    return {
        "valid_runs_count": len(runs),
        "expected_runs_count": expected_repetitions,
        "data_quality_observations": {k: compute_numeric_stats(vals) for k, vals in dq_series.items()},
        "validator_performance_metrics": {k: compute_numeric_stats(vals) for k, vals in val_series.items()},
    }


def aggregate_single_group(
    group_dir: Path,
    expected_repetitions: int = 5,
    expected_scenarios: Sequence[str] = EXPECTED_SCENARIOS,
    verify_artifacts: bool = True,
) -> Dict[str, Any]:
    """Validate and aggregate all scenario statistics for a single group."""
    validation = validate_group_runs(
        group_dir=group_dir,
        expected_repetitions=expected_repetitions,
        expected_scenarios=expected_scenarios,
        verify_artifacts=verify_artifacts,
    )

    runs_by_scn: Dict[str, List[Dict[str, Any]]] = {scn: [] for scn in expected_scenarios}
    for r in validation["valid_runs"]:
        runs_by_scn.setdefault(str(r["scenario_id"]), []).append(r)

    scenario_statistics: Dict[str, Any] = {}
    for scn_id, scn_runs in runs_by_scn.items():
        if not scn_runs:
            continue
        scn_runs_sorted = sorted(scn_runs, key=lambda x: int(x["run_number"]))
        scenario_statistics[scn_id] = {
            "scenario_code": SCENARIO_SHORT_CODE.get(scn_id, scn_id),
            **_compute_scenario_stats(scn_runs_sorted, expected_repetitions=expected_repetitions),
        }

    return {
        "group_id": validation["group_id"],
        "dataset_id": validation["dataset_id"],
        "dataset_checksum_sha256": validation["dataset_checksum_sha256"],
        "group_validation_status": validation["group_validation_status"],
        "expected_runs_count": validation["expected_runs_count"],
        "valid_runs_count": validation["valid_runs_count"],
        "excluded_runs_count": validation["excluded_runs_count"],
        "missing_runs_count": validation["missing_runs_count"],
        "excluded_runs": validation["excluded_runs"],
        "missing_runs": validation["missing_runs"],
        "source_files": validation["source_files"],
        "checksum_consistent": validation["checksum_consistent"],
        "std_convention": STD_CONVENTION,
        "scenario_statistics": scenario_statistics,
        "validated_runs": validation["valid_runs"],
    }


def build_scenario_comparison_rows(aggregated_group: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flatten separated metric families into tabular comparison rows for CSV/display."""
    rows: List[Dict[str, Any]] = []
    group_id = aggregated_group["group_id"]
    for scn_id, scn_data in aggregated_group.get("scenario_statistics", {}).items():
        scn_code = scn_data.get("scenario_code", scn_id)
        for category, bucket_key in (
            ("data_quality_dimension", "data_quality_observations"),
            ("validator_performance", "validator_performance_metrics"),
        ):
            metrics_map = scn_data.get(bucket_key, {})
            for metric_name, stat in metrics_map.items():
                rows.append({
                    "group_id": group_id,
                    "scenario_id": scn_id,
                    "scenario_code": scn_code,
                    "metric_category": category,
                    "metric": metric_name,
                    "count": stat["count"],
                    "mean": "N/A" if stat["mean"] is None else stat["mean"],
                    "std": "N/A" if stat["std"] is None else stat["std"],
                    "min": "N/A" if stat["min"] is None else stat["min"],
                    "max": "N/A" if stat["max"] is None else stat["max"],
                    "median": "N/A" if stat["median"] is None else stat["median"],
                    "std_convention": stat["std_convention"],
                })
    return rows


def export_scenario_statistics_csv(aggregated_group: Dict[str, Any], out_csv_path: Path) -> Path:
    """Export flattened scenario comparison statistics to CSV."""
    rows = build_scenario_comparison_rows(aggregated_group)
    out_csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "group_id",
        "scenario_id",
        "scenario_code",
        "metric_category",
        "metric",
        "count",
        "mean",
        "std",
        "min",
        "max",
        "median",
        "std_convention",
    ]
    with open(out_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return out_csv_path


def aggregate_multiple_groups(
    results_root: Path,
    group_ids: Optional[Sequence[str]] = None,
    expected_repetitions: int = 5,
    verify_artifacts: bool = True,
) -> Dict[str, Any]:
    """Aggregate one, several, or all expected groups (GRP-01..GRP-07) cleanly.

    Never invents or pads results for missing groups; explicitly differentiates
    group-level summaries vs pooled statistics across available groups and
    reports exact missing groups.
    """
    target_groups = list(group_ids) if group_ids is not None else list(EXPECTED_GROUPS)
    available_groups: Dict[str, Dict[str, Any]] = {}
    missing_groups: List[str] = []
    group_errors: Dict[str, str] = {}

    all_valid_runs_by_scn: Dict[str, List[Dict[str, Any]]] = {scn: [] for scn in EXPECTED_SCENARIOS}
    total_valid = 0
    total_excluded = 0

    for g_id in target_groups:
        g_dir = results_root / g_id
        if not g_dir.exists() or not (g_dir / "experiment_results.json").exists():
            missing_groups.append(g_id)
            continue
        try:
            g_agg = aggregate_single_group(
                group_dir=g_dir,
                expected_repetitions=expected_repetitions,
                verify_artifacts=verify_artifacts,
            )
            available_groups[g_id] = {k: v for k, v in g_agg.items() if k != "validated_runs"}
            total_valid += g_agg["valid_runs_count"]
            total_excluded += g_agg["excluded_runs_count"]
            for run in g_agg["validated_runs"]:
                all_valid_runs_by_scn.setdefault(str(run["scenario_id"]), []).append(run)
        except Exception as exc:
            group_errors[g_id] = str(exc)

    # Pooled statistics across available groups (kept distinct from per-group stats)
    pooled_by_scenario: Dict[str, Any] = {}
    for scn_id, scn_runs in all_valid_runs_by_scn.items():
        if not scn_runs:
            continue
        # Pool both across runs and report group count contributing to this scenario
        contributing_groups = sorted({str(r["group_id"]) for r in scn_runs})
        pooled_stats = _compute_scenario_stats(scn_runs, expected_repetitions=len(scn_runs))
        pooled_by_scenario[scn_id] = {
            "scenario_code": SCENARIO_SHORT_CODE.get(scn_id, scn_id),
            "contributing_groups": contributing_groups,
            "contributing_groups_count": len(contributing_groups),
            "note": "Pooled across nested (group x repetition) runs; always interpret alongside per-group stats.",
            **pooled_stats,
        }

    expected_full_total = len(EXPECTED_GROUPS) * len(EXPECTED_SCENARIOS) * expected_repetitions
    all_175_complete = (
        set(target_groups) == set(EXPECTED_GROUPS)
        and not missing_groups
        and not group_errors
        and total_excluded == 0
        and total_valid == expected_full_total
        and all(g["group_validation_status"] == "VALID_COMPLETE" for g in available_groups.values())
    )

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "results_root": str(results_root),
        "requested_groups": target_groups,
        "available_groups": sorted(available_groups.keys()),
        "missing_groups": missing_groups,
        "group_errors": group_errors,
        "total_valid_runs": total_valid,
        "total_excluded_runs": total_excluded,
        "expected_full_experiment_runs": expected_full_total,
        "all_175_runs_complete": all_175_complete,
        "groups": available_groups,
        "pooled_across_available_groups": pooled_by_scenario,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CampusFlow UAS Statistical Aggregation Engine")
    parser.add_argument("--results-root", type=Path, default=Path("experiments/results"))
    parser.add_argument("--group-id", default=None, help="Specific group (GRP-01..GRP-07) or omit for cross-group")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory for JSON/CSV summary")
    parser.add_argument("--repetitions", type=int, default=5)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.group_id:
        g_dir = args.results_root / args.group_id
        agg = aggregate_single_group(g_dir, expected_repetitions=args.repetitions)
        out_dir = args.output_dir or g_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        serializable = {k: v for k, v in agg.items() if k != "validated_runs"}
        (out_dir / "statistical_summary.json").write_text(
            json.dumps(serializable, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        export_scenario_statistics_csv(agg, out_dir / "scenario_statistics.csv")
        print(
            f"[AGGREGATED] Group={agg['group_id']} Status={agg['group_validation_status']} "
            f"Valid={agg['valid_runs_count']}/{agg['expected_runs_count']} Excluded={agg['excluded_runs_count']}"
        )
        return 0 if agg["valid_runs_count"] > 0 else 1

    multi = aggregate_multiple_groups(args.results_root, expected_repetitions=args.repetitions)
    out_dir = args.output_dir or args.results_root
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cross_group_summary.json").write_text(
        json.dumps(multi, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[CROSS-GROUP] Available={multi['available_groups']} Missing={multi['missing_groups']} "
        f"TotalValid={multi['total_valid_runs']}/{multi['expected_full_experiment_runs']} "
        f"Complete175={multi['all_175_runs_complete']}"
    )
    return 0 if multi["available_groups"] else 1


if __name__ == "__main__":
    sys.exit(main())
