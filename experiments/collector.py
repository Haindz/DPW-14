"""Structured Experiment Result Collector for CampusFlow UAS.

Reuses existing CampusFlow validation engines (`plugins.validation.validator.BatchValidator`)
and separates Record-Level detection evaluation from Dataset-Level completeness
reconciliation without modifying the canonical 15-field schema or adding new
infrastructure services.
"""

import csv
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from . import LAYER3_DIR, compute_canonical_sha256
from .config import ExperimentRunConfig
from .ground_truth import reconcile_expected_vs_observed_ids

if str(LAYER3_DIR) not in sys.path:
    sys.path.insert(0, str(LAYER3_DIR))

from plugins.validation.validator import BatchValidator  # noqa: E402


def _safe_div(numerator: int, denominator: int) -> Optional[float]:
    """Return rounded ratio or None when denominator is zero (no artificial 1.0)."""
    if denominator <= 0:
        return None
    return round(numerator / denominator, 4)


def _extract_event_timestamps(records: List[Dict[str, Any]]) -> Dict[str, Optional[str]]:
    """Compute min and max ISO event timestamps from observed records."""
    parsed: List[Tuple[datetime, str]] = []
    for rec in records:
        raw_ts = rec.get("timestamp")
        if not isinstance(raw_ts, str):
            continue
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            parsed.append((dt, raw_ts))
        except ValueError:
            continue
    if not parsed:
        return {"min_event_ts": None, "max_event_ts": None}
    parsed.sort(key=lambda item: item[0])
    return {
        "min_event_ts": parsed[0][1],
        "max_event_ts": parsed[-1][1],
    }


def _extract_timeliness_summary(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Summarize arrival lag semantics, separating simulated delay, clock skew, and future events."""
    positive_lags: List[float] = []
    negative_lags: List[float] = []
    on_time_count = 0
    clock_skew_count = 0
    future_event_count = 0
    delayed_arrival_count = 0
    modes: Set[str] = set()
    max_sla = manifest.get("max_staleness_seconds", 86400)
    max_future_skew = 300.0
    batch_ref = manifest.get("batch_reference_time")
    utc_consistent = True

    for entry in manifest.get("records", []):
        if entry.get("omitted", False):
            continue
        t_meta = entry.get("timeliness_metadata") or {}
        lag = t_meta.get("arrival_lag_seconds")
        sla = t_meta.get("max_staleness_seconds", max_sla)
        mode = t_meta.get("delay_measurement_mode")
        ev_ts = t_meta.get("event_timestamp")
        arr_ts = t_meta.get("simulated_arrival_timestamp")
        if ev_ts and not str(ev_ts).endswith("Z"):
            utc_consistent = False
        if arr_ts and not str(arr_ts).endswith("Z"):
            utc_consistent = False
        if mode:
            modes.add(str(mode))
        if isinstance(lag, (int, float)):
            lag_val = float(lag)
            if lag_val < 0.0:
                negative_lags.append(lag_val)
                if lag_val < -max_future_skew:
                    future_event_count += 1
                else:
                    clock_skew_count += 1
            else:
                positive_lags.append(lag_val)
                if isinstance(sla, (int, float)) and lag_val > float(sla):
                    delayed_arrival_count += 1
                else:
                    on_time_count += 1

    return {
        "time_basis": "UTC (ISO-8601 Z)",
        "time_basis_consistent": utc_consistent,
        "batch_reference_time": batch_ref,
        "max_staleness_seconds": max_sla,
        "max_future_skew_seconds": int(max_future_skew),
        "measurement_modes": sorted(modes) if modes else ["not_recorded"],
        "measured_records": len(positive_lags) + len(negative_lags),
        "classification_counts": {
            "on_time": on_time_count,
            "clock_skew_minor_negative": clock_skew_count,
            "future_event_violation": future_event_count,
            "simulated_delayed_arrival_violation": delayed_arrival_count,
        },
        "positive_delay_stats_seconds": {
            "count": len(positive_lags),
            "min": round(min(positive_lags), 3) if positive_lags else None,
            "max": round(max(positive_lags), 3) if positive_lags else None,
            "mean": round(sum(positive_lags) / len(positive_lags), 3) if positive_lags else None,
        },
        "negative_lag_stats_seconds": {
            "count": len(negative_lags),
            "min": round(min(negative_lags), 3) if negative_lags else None,
            "max": round(max(negative_lags), 3) if negative_lags else None,
        },
        "sla_breach_count": delayed_arrival_count + future_event_count,
    }


def compare_against_ground_truth(
    input_records: List[Dict[str, Any]],
    valid_records: List[Dict[str, Any]],
    quarantined_records: List[Dict[str, Any]],
    manifest: Dict[str, Any],
) -> Dict[str, Any]:
    """Compare pipeline detection results against ground truth with strict unit separation.

    Unit 1 — Record-level evaluation (unit = observed input records):
      Matches each present ground-truth entry by exact 1-based input index
      (via `quarantine["source_record"]`), preventing any collision on NULL or
      duplicated `transaction_id` values. Asserts:
        TP + FP + TN + FN == len(input_records).

    Unit 2 — Dataset-level completeness reconciliation (unit = baseline expected records):
      Reconciles expected baseline IDs vs observed input IDs without mixing
      omitted records into record-level FN.
    """
    present_entries = [e for e in manifest.get("records", []) if not e.get("omitted", False)]
    observed_count = len(input_records)

    # Extract 1-based indices of quarantined records directly from BatchValidator metadata
    quarantined_indices: Set[int] = set()
    invalid_index_tracking = False
    for q in quarantined_records:
        src_idx = q.get("source_record")
        if isinstance(src_idx, int) and 1 <= src_idx <= observed_count:
            quarantined_indices.add(src_idx)
        else:
            invalid_index_tracking = True

    tp = fp = tn = fn = 0
    missed_faults: List[Dict[str, Any]] = []
    false_rejections: List[Dict[str, Any]] = []
    by_dimension: Dict[str, Dict[str, int]] = {
        dim: {"total": 0, "detected": 0, "missed": 0}
        for dim in ("E1", "E2", "E3", "E4")
    }

    # Build lookup by record_index (1-based position in input_records)
    gt_by_index: Dict[int, Dict[str, Any]] = {}
    duplicate_index_error = False
    for entry in present_entries:
        rec_idx = entry.get("record_index")
        if not isinstance(rec_idx, int) or rec_idx in gt_by_index:
            duplicate_index_error = True
        else:
            gt_by_index[rec_idx] = entry

    evaluation_valid = True
    evaluation_errors: List[str] = []

    if invalid_index_tracking:
        evaluation_valid = False
        evaluation_errors.append("Quarantined record missing valid 1-based source_record index.")
    if duplicate_index_error or len(present_entries) != observed_count or len(gt_by_index) != observed_count:
        evaluation_valid = False
        evaluation_errors.append(
            f"Present ground-truth count ({len(present_entries)}) does not match observed input count ({observed_count})."
        )
    if len(valid_records) + len(quarantined_records) != observed_count:
        evaluation_valid = False
        evaluation_errors.append(
            f"Valid ({len(valid_records)}) + Quarantined ({len(quarantined_records)}) != Observed ({observed_count})."
        )

    for idx in range(1, observed_count + 1):
        entry = gt_by_index.get(idx)
        if entry is None:
            continue
        exp_valid = bool(entry.get("expected_valid", True))
        dim = entry.get("fault_dimension")
        is_quarantined = idx in quarantined_indices

        if not exp_valid and dim in by_dimension:
            by_dimension[dim]["total"] += 1

        if exp_valid:
            if not is_quarantined:
                tn += 1
            else:
                fp += 1
                false_rejections.append({
                    "record_index": idx,
                    "transaction_id": entry.get("transaction_id"),
                    "original_transaction_id": entry.get("original_transaction_id"),
                })
        else:
            if is_quarantined:
                tp += 1
                if dim in by_dimension:
                    by_dimension[dim]["detected"] += 1
            else:
                fn += 1
                if dim in by_dimension:
                    by_dimension[dim]["missed"] += 1
                missed_faults.append({
                    "record_index": idx,
                    "transaction_id": entry.get("transaction_id"),
                    "original_transaction_id": entry.get("original_transaction_id"),
                    "injection_id": entry.get("injection_id"),
                    "fault_dimension": dim,
                    "fault_type": entry.get("fault_type"),
                    "reason": "passed_existing_contract",
                })

    evaluated_sum = tp + fp + tn + fn
    conservation_valid = (evaluated_sum == observed_count)
    if not conservation_valid:
        evaluation_valid = False
        evaluation_errors.append(
            f"Conservation check failed: TP({tp})+FP({fp})+TN({tn})+FN({fn})={evaluated_sum} != observed({observed_count})."
        )

    # Strict zero-denominator metrics (no artificial 1.0 when positive/negative sample is absent)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    detection_rate = recall
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1_score: Optional[float] = round((2 * precision * recall) / (precision + recall), 4)
    else:
        f1_score = None
    accuracy = _safe_div(tp + tn, evaluated_sum)
    specificity_tnr = _safe_div(tn, tn + fp)
    false_positive_rate = _safe_div(fp, fp + tn)
    quarantine_rate_percent = round((len(quarantined_records) / observed_count) * 100.0, 4) if observed_count > 0 else None

    # Unit 2: Dataset-level completeness reconciliation (handles E2_RECORD_OMISSION)
    dataset_reconciliation = reconcile_expected_vs_observed_ids(manifest, input_records)

    return {
        "evaluation_valid": evaluation_valid,
        "evaluation_errors": evaluation_errors,
        "record_level_evaluation": {
            "unit_of_analysis": "record_level_observed_input",
            "evaluated_records_count": evaluated_sum,
            "observed_input_count": observed_count,
            "conservation_valid": conservation_valid,
            "confusion_matrix": {
                "true_positives": tp,
                "false_positives": fp,
                "true_negatives": tn,
                "false_negatives": fn,
            },
            "metrics": {
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score,
                "accuracy": accuracy,
                "specificity_tnr": specificity_tnr,
                "false_positive_rate": false_positive_rate,
                "detection_rate": detection_rate,
                "quarantine_rate_percent": quarantine_rate_percent,
            },
            "by_dimension": by_dimension,
            "missed_faults": missed_faults,
            "false_rejections": false_rejections,
        },
        "dataset_level_reconciliation": dataset_reconciliation,
    }


def collect_validation_experiment_result(
    run_config: ExperimentRunConfig,
    input_records: List[Dict[str, Any]],
    manifest: Dict[str, Any],
    pipeline_logs: Optional[Dict[str, Any]] = None,
    artifacts_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute validation on input_records via existing BatchValidator and collect full metrics."""
    started_dt = datetime.now(timezone.utc)
    t0 = time.perf_counter()

    validator = BatchValidator(batch_id=run_config.batch_id)
    valid_records, quarantined_records, audit_report = validator.validate_records(input_records)

    elapsed_sec = round(time.perf_counter() - t0, 6)
    completed_dt = datetime.now(timezone.utc)

    observed_cnt = len(input_records)
    valid_cnt = len(valid_records)
    invalid_cnt = len(quarantined_records)
    quarantine_rate_pct = round((invalid_cnt / observed_cnt) * 100.0, 4) if observed_cnt > 0 else 0.0
    per_record_latency_ms = round((elapsed_sec * 1000.0) / observed_cnt, 6) if observed_cnt > 0 else None

    # Matches exact branching rule in campusflow_canteen_e2e_dag.py line 444
    branch_decision = "VALID" if (quarantine_rate_pct <= 10.0 and valid_cnt > 0) else ("VALID" if observed_cnt == 0 else "INVALID")
    pipeline_status = "SUCCESS" if branch_decision == "VALID" else "REJECTED"

    gt_comparison = compare_against_ground_truth(
        input_records=input_records,
        valid_records=valid_records,
        quarantined_records=quarantined_records,
        manifest=manifest,
    )
    rec_eval = gt_comparison["record_level_evaluation"]
    ds_recon = gt_comparison["dataset_level_reconciliation"]
    event_ts_summary = _extract_event_timestamps(input_records)
    timeliness_summary = _extract_timeliness_summary(manifest)

    input_checksum = manifest.get("input_checksum_sha256") or compute_canonical_sha256(input_records)
    injected_checksum = manifest.get("injected_payload_checksum_sha256") or compute_canonical_sha256(input_records)

    output_locations: Dict[str, Optional[str]] = {
        "input_dataset": run_config.dataset_source,
        "ground_truth_manifest": None,
        "injected_dataset": None,
        "valid_output": None,
        "quarantine_output": None,
        "result_json": None,
        "summary_csv": None,
    }

    if artifacts_dir is not None:
        run_dir = Path(artifacts_dir) / run_config.group_id / run_config.scenario_id / f"run_{run_config.run_number:02d}"
        run_dir.mkdir(parents=True, exist_ok=True)
        gt_path = run_dir / "ground_truth_manifest.json"
        inj_path = run_dir / "injected_dataset.json"
        val_path = run_dir / "valid_output.json"
        quar_path = run_dir / "quarantine_output.json"

        with open(gt_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        with open(inj_path, "w", encoding="utf-8") as f:
            json.dump(input_records, f, indent=2, ensure_ascii=False)
        with open(val_path, "w", encoding="utf-8") as f:
            json.dump(valid_records, f, indent=2, ensure_ascii=False)
        with open(quar_path, "w", encoding="utf-8") as f:
            json.dump(quarantined_records, f, indent=2, ensure_ascii=False)

        output_locations["ground_truth_manifest"] = str(gt_path)
        output_locations["injected_dataset"] = str(inj_path)
        output_locations["valid_output"] = str(val_path)
        output_locations["quarantine_output"] = str(quar_path)

    effective_duration = (
        pipeline_logs.get("processing_duration_seconds", elapsed_sec)
        if pipeline_logs
        else elapsed_sec
    )

    result: Dict[str, Any] = {
        "experiment_id": run_config.experiment_id,
        "group_id": run_config.group_id,
        "scenario_id": run_config.scenario_id,
        "scenario_type": run_config.scenario_type,
        "dataset_id": run_config.dataset_id,
        "run_number": run_config.run_number,
        "seed": run_config.seed,
        "batch_id": run_config.batch_id,
        "input_checksum_sha256": input_checksum,
        "injected_payload_checksum_sha256": injected_checksum,
        "fault_profile": manifest.get("fault_profile_snapshot") or asdict(run_config.fault_profile),
        "execution_started_at": started_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "execution_completed_at": completed_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "output_locations": output_locations,
        "input_records": observed_cnt,
        "valid_records": valid_cnt,
        "invalid_records": invalid_cnt,
        "quarantine_rate_percent": quarantine_rate_pct,
        "processing_duration_seconds": effective_duration,
        "per_record_latency_ms": per_record_latency_ms,
        "ingestion_timestamps": {
            "started_at": started_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "completed_at": completed_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "event_timestamps": event_ts_summary,
        "timeliness_summary": timeliness_summary,
        "execution_status": {
            "branch_decision": branch_decision,
            "pipeline_status": pipeline_status,
            "evaluation_valid": gt_comparison["evaluation_valid"],
            "evaluation_errors": gt_comparison["evaluation_errors"],
            "external_pipeline_logs": pipeline_logs or {},
        },
        "detection_results": {
            "validator_audit": audit_report,
            "unit_of_analysis": rec_eval["unit_of_analysis"],
            **rec_eval["metrics"],
            "by_dimension": rec_eval["by_dimension"],
        },
        "ground_truth_comparison": gt_comparison,
        "dataset_level_reconciliation": ds_recon,
    }
    return result


def _fmt_csv_val(val: Any) -> Any:
    return "N/A" if val is None else val


def export_experiment_results(results: List[Dict[str, Any]], output_dir: Path) -> Tuple[Path, Path]:
    """Persist detailed per-run JSON results and aggregated summary CSV, updating output_locations."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "experiment_results.json"
    csv_path = out_dir / "experiment_summary.csv"

    for r in results:
        locs = r.setdefault("output_locations", {})
        locs["result_json"] = str(json_path)
        locs["summary_csv"] = str(csv_path)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    fieldnames = [
        "experiment_id",
        "group_id",
        "dataset_id",
        "scenario_id",
        "scenario_type",
        "run_number",
        "seed",
        "batch_id",
        "fault_profile_id",
        "configured_fault_rate",
        "input_checksum_sha256",
        "injected_payload_checksum_sha256",
        "input_records",
        "valid_records",
        "invalid_records",
        "quarantine_rate_percent",
        "branch_decision",
        "pipeline_status",
        "evaluation_valid",
        "conservation_valid",
        "processing_duration_seconds",
        "per_record_latency_ms",
        "true_positives",
        "false_positives",
        "true_negatives",
        "false_negatives",
        "precision",
        "recall",
        "f1_score",
        "accuracy",
        "specificity_tnr",
        "false_positive_rate",
        "detection_rate",
        "expected_count",
        "observed_count",
        "omission_count",
        "completeness_rate",
        "execution_started_at",
        "execution_completed_at",
        "min_event_ts",
        "max_event_ts",
    ]

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            rec_eval = r["ground_truth_comparison"]["record_level_evaluation"]
            cm = rec_eval["confusion_matrix"]
            met = rec_eval["metrics"]
            ds_recon = r["dataset_level_reconciliation"]
            fp_profile = r["fault_profile"]
            writer.writerow({
                "experiment_id": r["experiment_id"],
                "group_id": r["group_id"],
                "dataset_id": r["dataset_id"],
                "scenario_id": r["scenario_id"],
                "scenario_type": r["scenario_type"],
                "run_number": r["run_number"],
                "seed": r["seed"],
                "batch_id": r["batch_id"],
                "fault_profile_id": fp_profile.get("profile_id"),
                "configured_fault_rate": fp_profile.get("fault_rate"),
                "input_checksum_sha256": r["input_checksum_sha256"],
                "injected_payload_checksum_sha256": r["injected_payload_checksum_sha256"],
                "input_records": r["input_records"],
                "valid_records": r["valid_records"],
                "invalid_records": r["invalid_records"],
                "quarantine_rate_percent": _fmt_csv_val(r["quarantine_rate_percent"]),
                "branch_decision": r["execution_status"]["branch_decision"],
                "pipeline_status": r["execution_status"]["pipeline_status"],
                "evaluation_valid": r["execution_status"]["evaluation_valid"],
                "conservation_valid": rec_eval["conservation_valid"],
                "processing_duration_seconds": r["processing_duration_seconds"],
                "per_record_latency_ms": _fmt_csv_val(r["per_record_latency_ms"]),
                "true_positives": cm["true_positives"],
                "false_positives": cm["false_positives"],
                "true_negatives": cm["true_negatives"],
                "false_negatives": cm["false_negatives"],
                "precision": _fmt_csv_val(met["precision"]),
                "recall": _fmt_csv_val(met["recall"]),
                "f1_score": _fmt_csv_val(met["f1_score"]),
                "accuracy": _fmt_csv_val(met["accuracy"]),
                "specificity_tnr": _fmt_csv_val(met["specificity_tnr"]),
                "false_positive_rate": _fmt_csv_val(met["false_positive_rate"]),
                "detection_rate": _fmt_csv_val(met["detection_rate"]),
                "expected_count": ds_recon["expected_count"],
                "observed_count": ds_recon["observed_count"],
                "omission_count": ds_recon["omission_count"],
                "completeness_rate": _fmt_csv_val(ds_recon["completeness_rate"]),
                "execution_started_at": r["execution_started_at"],
                "execution_completed_at": r["execution_completed_at"],
                "min_event_ts": _fmt_csv_val(r["event_timestamps"]["min_event_ts"]),
                "max_event_ts": _fmt_csv_val(r["event_timestamps"]["max_event_ts"]),
            })

    return json_path, csv_path


SOFTWARE_VERSION = "campusflow-uas-task8.4.3"


def analyze_group_experiment_evidence(
    group_id: str,
    results_dir: Path,
    output_dir: Path,
    config_path: Optional[Path] = None,
    expected_repetitions: int = 5,
    verify_artifacts: bool = True,
) -> Dict[str, Any]:
    """Run statistical aggregation, governance-gated scoring, and visualization for one group.

    Writes student-facing outputs into `output_dir`:
      - statistical_summary.json
      - scenario_statistics.csv
      - quality_score_results.json
      - quality_score_summary.csv
      - score_manifest.json  (full provenance tracing back to source runs)
      - figures/             (only valid charts + underlying CSV/JSON chart data)
    """
    from .aggregate_results import aggregate_single_group, export_scenario_statistics_csv
    from .quality_score import (
        DEFAULT_QUALITY_SCORE_CONFIG,
        evaluate_group_quality_scores,
    )
    from .quality_visualization import generate_group_visualizations

    eff_cfg = config_path or DEFAULT_QUALITY_SCORE_CONFIG
    group_dir = Path(results_dir)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    agg = aggregate_single_group(
        group_dir=group_dir,
        expected_repetitions=expected_repetitions,
        verify_artifacts=verify_artifacts,
    )
    agg_serializable = {k: v for k, v in agg.items() if k != "validated_runs"}
    stat_json_path = out_dir / "statistical_summary.json"
    stat_json_path.write_text(json.dumps(agg_serializable, indent=2, ensure_ascii=False), encoding="utf-8")

    stat_csv_path = export_scenario_statistics_csv(agg, out_dir / "scenario_statistics.csv")

    score_res = evaluate_group_quality_scores(
        group_id=group_id,
        aggregated_group=agg,
        config_path=eff_cfg,
    )
    qs_json_path = out_dir / "quality_score_results.json"
    qs_json_path.write_text(json.dumps(score_res, indent=2, ensure_ascii=False), encoding="utf-8")

    qs_csv_path = out_dir / "quality_score_summary.csv"
    qs_rows = score_res.get("scenario_quality_scores", [])
    qs_fields = [
        "group_id",
        "scenario_id",
        "valid_runs",
        "observed_completeness_eq3_mean",
        "observed_content_completeness_eq2_mean",
        "observed_eq7_completeness_mean",
        "observed_post_quarantine_purity_mean",
        "wqs",
        "wqs_status",
        "lwqs",
        "lwqs_status",
        "qsd",
        "qsd_status",
    ]
    with open(qs_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=qs_fields)
        writer.writeheader()
        for row in qs_rows:
            writer.writerow({k: ("N/A" if row.get(k) is None else row.get(k)) for k in qs_fields})

    figures_dir = out_dir / "figures"
    viz_summary = generate_group_visualizations(
        aggregated_group=agg,
        score_results=score_res,
        figures_dir=figures_dir,
    )

    # Full run-level provenance without leaking ground-truth records into score tables
    run_traceability: List[Dict[str, Any]] = []
    for run in agg.get("validated_runs", []):
        out_locs = run.get("output_locations", {}) or {}
        run_traceability.append({
            "scenario_id": run.get("scenario_id"),
            "run_number": run.get("run_number"),
            "batch_id": run.get("batch_id"),
            "input_checksum_sha256": run.get("input_checksum_sha256"),
            "ground_truth_manifest": out_locs.get("ground_truth_manifest"),
            "valid_output": out_locs.get("valid_output"),
            "quarantine_output": out_locs.get("quarantine_output"),
            "result_json": out_locs.get("result_json"),
        })

    manifest_out = {
        "group_id": group_id,
        "dataset_id": agg.get("dataset_id"),
        "source_dataset_checksum": agg.get("dataset_checksum_sha256"),
        "source_experiment_result_files": agg.get("source_files", []),
        "included_runs_count": agg.get("valid_runs_count", 0),
        "excluded_runs_count": agg.get("excluded_runs_count", 0),
        "exclusion_reasons": agg.get("excluded_runs", []),
        "missing_runs_count": agg.get("missing_runs_count", 0),
        "missing_runs": agg.get("missing_runs", []),
        "formula_version": score_res.get("formula_version"),
        "configuration_checksum": score_res.get("config_sha256"),
        "config_approval_status": score_res.get("config_approval_status"),
        "wqs_status": score_res.get("wqs_status"),
        "lwqs_status": score_res.get("lwqs_status"),
        "qsd_status": score_res.get("qsd_status"),
        "generation_timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "software_version": SOFTWARE_VERSION,
        "generated_outputs": {
            "statistical_summary_json": str(stat_json_path),
            "scenario_statistics_csv": str(stat_csv_path),
            "quality_score_results_json": str(qs_json_path),
            "quality_score_summary_csv": str(qs_csv_path),
            "visualizations": viz_summary,
        },
        "run_traceability": run_traceability,
    }
    score_manifest_path = out_dir / "score_manifest.json"
    score_manifest_path.write_text(json.dumps(manifest_out, indent=2, ensure_ascii=False), encoding="utf-8")

    return manifest_out


def verify_group_evidence_bundle(
    group_id: str,
    uas_root: Path,
    results_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Verify completeness of a group's final evidence package prior to submission bundling."""
    required_stage_dirs = (
        "01-ENVIRONMENT",
        "02-BASELINE",
        "03-ACCURACY",
        "04-COMPLETENESS",
        "05-CONSISTENCY",
        "06-TIMELINESS",
        "07-QUALITY-SCORE",
        "08-REPORTING",
    )
    stage_scenario_map = {
        "02-BASELINE": "SCN-E0-BASE",
        "03-ACCURACY": "SCN-E1-ACC",
        "04-COMPLETENESS": "SCN-E2-COMP",
        "05-CONSISTENCY": "SCN-E3-CONS",
        "06-TIMELINESS": "SCN-E4-TIME",
    }
    missing_items: List[str] = []
    stage_file_counts: Dict[str, int] = {}

    for stage in required_stage_dirs:
        stage_dir = uas_root / stage
        files = [p for p in stage_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"] if stage_dir.exists() else []
        stage_file_counts[stage] = len(files)
        if not files:
            missing_items.append(f"empty_stage:{stage}")

    env_dir = uas_root / "01-ENVIRONMENT"
    if not (env_dir / f"preflight_{group_id}.json").exists():
        missing_items.append(f"missing_preflight:01-ENVIRONMENT/preflight_{group_id}.json")
    ds_manifest_path = env_dir / "generated" / group_id / f"{group_id}_dataset_manifest.json"
    if not ds_manifest_path.exists():
        missing_items.append(f"missing_dataset_manifest:01-ENVIRONMENT/generated/{group_id}/{group_id}_dataset_manifest.json")

    for stage_name, scn_id in stage_scenario_map.items():
        for r_num in range(1, 6):
            rm_path = uas_root / stage_name / group_id / scn_id / f"run_{r_num:02d}" / "run_manifest.json"
            if not rm_path.exists():
                missing_items.append(f"missing_run_manifest:{stage_name}/{group_id}/{scn_id}/run_{r_num:02d}")
            else:
                try:
                    rm_obj = json.loads(rm_path.read_text(encoding="utf-8"))
                    if rm_obj.get("execution_status") != "COMPLETED":
                        missing_items.append(f"incomplete_run_status:{stage_name}/{scn_id}/run_{r_num:02d}")
                except Exception:
                    missing_items.append(f"invalid_run_manifest:{stage_name}/{scn_id}/run_{r_num:02d}")

    qs_group_dir = uas_root / "07-QUALITY-SCORE" / group_id
    for req_name in (
        "quality_score_results.json",
        "quality_score_summary.csv",
        "scenario_statistics.csv",
        "score_manifest.json",
    ):
        if not (qs_group_dir / req_name).exists():
            missing_items.append(f"missing_quality_score_file:07-QUALITY-SCORE/{group_id}/{req_name}")

    score_manifest_path = qs_group_dir / "score_manifest.json"
    if score_manifest_path.exists():
        try:
            sm_obj = json.loads(score_manifest_path.read_text(encoding="utf-8"))
            if int(sm_obj.get("included_runs_count", 0)) != 25 or int(sm_obj.get("missing_runs_count", 0)) != 0:
                missing_items.append(
                    f"incomplete_analyzed_runs:included={sm_obj.get('included_runs_count')},missing={sm_obj.get('missing_runs_count')}"
                )
        except Exception:
            missing_items.append(f"invalid_score_manifest:07-QUALITY-SCORE/{group_id}/score_manifest.json")

    figs_dir = qs_group_dir / "figures"
    for fig_name in ("scenario_comparison.png", "repetition_variation.png"):
        if not (figs_dir / fig_name).exists():
            missing_items.append(f"missing_figure:07-QUALITY-SCORE/{group_id}/figures/{fig_name}")

    if results_dir is not None and not (results_dir / "group_execution_summary.json").exists():
        missing_items.append(f"missing_results_summary:{results_dir / 'group_execution_summary.json'}")

    return {
        "group_id": group_id,
        "bundle_complete": len(missing_items) == 0,
        "missing_items": missing_items,
        "stage_file_counts": stage_file_counts,
    }


def _cli_main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="CampusFlow UAS Evidence Analyzer & Provenance Bundler")
    sub = parser.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="Analyze group experiment results and export tables/charts/manifest")
    p_an.add_argument("--group-id", required=True)
    p_an.add_argument("--results-dir", required=True, type=Path)
    p_an.add_argument("--output-dir", required=True, type=Path)
    p_an.add_argument("--config-path", default=None, type=Path)

    p_ver = sub.add_parser("verify-bundle", help="Verify group evidence completeness across 01..08 folders")
    p_ver.add_argument("--group-id", required=True)
    p_ver.add_argument("--uas-root", required=True, type=Path)
    p_ver.add_argument("--results-dir", default=None, type=Path)

    p_merge = sub.add_parser("merge-group", help="Merge 4 members' separated Validation + Full-Stack outputs into one group")
    p_merge.add_argument("--group-id", required=True)
    p_merge.add_argument("--member-dirs", nargs="+", required=True, type=Path)
    p_merge.add_argument("--output-base", required=True, type=Path)
    p_merge.add_argument("--allow-fewer-members", action="store_true")
    p_merge.add_argument("--expected-dataset-checksum", default=None)
    p_merge.add_argument("--student-uas-root", default=None, type=Path)

    p_ind = sub.add_parser("verify-individual", help="Verify an individual student's C01-C04 challenge evidence")
    p_ind.add_argument("--student-id", required=True)
    p_ind.add_argument("--group-id", required=True)
    p_ind.add_argument("--uas-root", required=True, type=Path)

    args = parser.parse_args(argv)
    if args.command == "analyze":
        manifest = analyze_group_experiment_evidence(
            group_id=args.group_id,
            results_dir=args.results_dir,
            output_dir=args.output_dir,
            config_path=args.config_path,
        )
        print(
            f"[ANALYZED] Group={manifest['group_id']} Included={manifest['included_runs_count']} "
            f"Excluded={manifest['excluded_runs_count']} WQS={manifest['wqs_status']} "
            f"LWQS={manifest['lwqs_status']} QSD={manifest['qsd_status']}"
        )
        print(f"  Manifest: {Path(args.output_dir) / 'score_manifest.json'}")
        return 0

    if args.command == "merge-group":
        from .multi_env import merge_group_member_outputs

        merged = merge_group_member_outputs(
            group_id=args.group_id,
            member_roots=args.member_dirs,
            output_base_dir=args.output_base,
            require_four_members=not args.allow_fewer_members,
            expected_dataset_checksum=args.expected_dataset_checksum,
            student_uas_root=args.student_uas_root,
        )
        print(json.dumps(merged, indent=2, ensure_ascii=False))
        return 0

    if args.command == "verify-individual":
        from .multi_env import verify_individual_challenge_evidence

        ind_status = verify_individual_challenge_evidence(
            uas_root=args.uas_root,
            student_id=args.student_id,
            group_id=args.group_id,
        )
        print(json.dumps(ind_status, indent=2, ensure_ascii=False))
        return 0 if ind_status["individual_bundle_complete"] else 2

    status = verify_group_evidence_bundle(
        group_id=args.group_id,
        uas_root=args.uas_root,
        results_dir=args.results_dir,
    )
    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0 if status["bundle_complete"] else 2


if __name__ == "__main__":
    sys.exit(_cli_main())
