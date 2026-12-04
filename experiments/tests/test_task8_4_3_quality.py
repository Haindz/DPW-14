"""Tests for Task 8.4.3: Peixoto et al. (2025) Quality Scores, Statistical Aggregation,
Visualization, Provenance, and GRP-01 Non-Destructive Integration.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.aggregate_results import (
    aggregate_multiple_groups,
    aggregate_single_group,
    compute_numeric_stats,
)
from experiments.collector import analyze_group_experiment_evidence, verify_group_evidence_bundle
from experiments.quality_score import (
    DEFAULT_QUALITY_SCORE_CONFIG,
    SourceBlockCounts,
    TemporalBlockObservation,
    compute_longitudinal_series,
    compute_lwqs,
    compute_qsd,
    compute_wqs,
    evaluate_group_quality_scores,
)
from experiments.quality_visualization import (
    generate_group_visualizations,
    plot_longitudinal_trend,
    plot_wqs_comparison,
)


# -----------------------------------------------------------------------------
# 9.1 Formula Unit Tests (Independent Hand-Calculated Fixtures)
# -----------------------------------------------------------------------------
def test_wqs_hand_calculated_and_validation():
    # Two sources S1 and S2; manually verify Eq. (7):
    # S1: a/n = 90/100 = 0.90, c/e = 95/100 = 0.95
    # S2: a/n = 40/50  = 0.80, c/e = 45/60  = 0.75
    # w_a=0.7, w_c=0.3; w_a^S1=0.6, w_a^S2=0.4; w_c^S1=0.5, w_c^S2=0.5
    # acc_comp  = 0.6*0.90 + 0.4*0.80 = 0.54 + 0.32 = 0.86
    # comp_comp = 0.5*0.95 + 0.5*0.75 = 0.475 + 0.375 = 0.85
    # WQS = 0.7*0.86 + 0.3*0.85 = 0.602 + 0.255 = 0.857
    obs = TemporalBlockObservation(
        block_index=1,
        timestamp="2026-11-22T10:00:00Z",
        sources={
            "S1": SourceBlockCounts(90, 100, 95, 100),
            "S2": SourceBlockCounts(40, 50, 45, 60),
        },
    )
    res = compute_wqs(
        obs,
        w_a=0.7,
        w_c=0.3,
        source_weights_a={"S1": 0.6, "S2": 0.4},
        source_weights_c={"S1": 0.5, "S2": 0.5},
    )
    assert res["accuracy_component"] == pytest.approx(0.86, abs=1e-12)
    assert res["completeness_component"] == pytest.approx(0.85, abs=1e-12)
    assert res["wqs"] == pytest.approx(0.857, abs=1e-12)

    # Weight normalization validation
    with pytest.raises(ValueError, match="sum to 1.0"):
        compute_wqs(obs, w_a=0.6, w_c=0.6, source_weights_a={"S1": 0.5, "S2": 0.5}, source_weights_c={"S1": 0.5, "S2": 0.5})

    with pytest.raises(ValueError, match="keys"):
        compute_wqs(obs, w_a=0.7, w_c=0.3, source_weights_a={"S1": 1.0}, source_weights_c={"S1": 0.5, "S2": 0.5})

    # Invalid count validation
    with pytest.raises(ValueError, match="complete_rows_count"):
        SourceBlockCounts(10, 100, 110, 100)  # c_j > e_j
    with pytest.raises(ValueError, match="observed_count"):
        SourceBlockCounts(10, 0, 0, 100)  # n_j == 0


def test_lwqs_window_exponential_decay_and_qsd_hand_calculated():
    # 4 chronological blocks, single source, w_a=0.7, w_c=0.3, m=2, beta=2.0
    blocks = [
        TemporalBlockObservation(1, "2026-11-22T10:00:00Z", {"S": SourceBlockCounts(50, 100, 50, 100)}),  # excluded at j=4 since m=2
        TemporalBlockObservation(2, "2026-11-22T10:01:00Z", {"S": SourceBlockCounts(80, 100, 90, 100)}),  # k=2 -> lag=1 -> f_2 = exp(-0.5)
        TemporalBlockObservation(3, "2026-11-22T10:02:00Z", {"S": SourceBlockCounts(100, 100, 80, 100)}), # k=3 -> lag=0 -> f_3 = exp(0)=1.0
        TemporalBlockObservation(4, "2026-11-22T10:03:00Z", {"S": SourceBlockCounts(70, 100, 70, 100)}),  # WQS_4 = 0.7*0.7 + 0.3*0.7 = 0.70
    ]

    # Initialization at j=1
    series = compute_longitudinal_series(blocks, m=2, beta=2.0, w_a=0.7, w_c=0.3)
    assert series[0]["lwqs"] is None
    assert series[0]["lwqs_status"] == "INITIAL_BLOCK_NO_HISTORY"
    assert series[0]["qsd"] == pytest.approx(1.0, abs=1e-12)  # Eq. (6): QSD_1 = 1

    # Hand calculate LWQS_4 (window K = {2, 3}, m=2, so block 1 is excluded):
    f2 = math.exp(-0.5)
    f3 = 1.0
    expected_acc_hist = (f2 * 80 + f3 * 100) / (f2 * 100 + f3 * 100)
    expected_comp_hist = (f2 * 90 + f3 * 80) / (f2 * 100 + f3 * 100)
    expected_lwqs_4 = 0.7 * expected_acc_hist + 0.3 * expected_comp_hist
    expected_qsd_4 = 0.70 - expected_lwqs_4  # negative sign preserved!

    j4 = series[3]
    assert len(j4["lwqs_detail"]["contributing_blocks"]) == 2
    assert [b["block_index"] for b in j4["lwqs_detail"]["contributing_blocks"]] == [2, 3]
    assert j4["lwqs"] == pytest.approx(expected_lwqs_4, abs=1e-12)
    assert j4["qsd"] < 0.0
    assert j4["qsd"] == pytest.approx(expected_qsd_4, abs=1e-12)

    # Higher beta gives more weight to older block k=2 vs smaller beta
    lwqs_small_beta = compute_lwqs(blocks, target_pos=3, m=2, beta=0.5, w_a=0.7, w_c=0.3)
    lwqs_large_beta = compute_lwqs(blocks, target_pos=3, m=2, beta=10.0, w_a=0.7, w_c=0.3)
    assert lwqs_small_beta["contributing_blocks"][0]["decay_weight_fk"] < lwqs_large_beta["contributing_blocks"][0]["decay_weight_fk"]

    # Reject non-monotonic timestamps / unordered blocks
    bad_blocks = [
        TemporalBlockObservation(1, "2026-11-22T10:05:00Z", {"S": SourceBlockCounts(90, 100, 90, 100)}),
        TemporalBlockObservation(2, "2026-11-22T10:01:00Z", {"S": SourceBlockCounts(90, 100, 90, 100)}),
    ]
    with pytest.raises(ValueError, match="strictly chronological"):
        compute_longitudinal_series(bad_blocks, m=2, beta=2.0, w_a=0.7, w_c=0.3)

    # Never substitute WQS when LWQS is unavailable for j > 1
    with pytest.raises(ValueError, match="never substitute WQS"):
        compute_qsd(j=2, wqs=0.85, lwqs=None)


def test_governance_gate_blocks_unapproved_weights():
    mock_agg = {
        "group_id": "GRP-01",
        "dataset_id": "DS-GRP-01",
        "dataset_checksum_sha256": "abc123",
        "scenario_statistics": {
            "SCN-E0-BASE": {
                "valid_runs_count": 5,
                "data_quality_observations": {
                    "completeness_rate": {"mean": 1.0},
                    "content_completeness_ratio": {"mean": 1.0},
                    "eq7_completeness_ratio": {"mean": 1.0},
                    "post_quarantine_purity": {"mean": 1.0},
                },
            }
        },
    }
    res = evaluate_group_quality_scores("GRP-01", mock_agg, config_path=DEFAULT_QUALITY_SCORE_CONFIG)
    assert res["config_approval_status"] == "PENDING_LECTURER_APPROVAL"
    assert res["wqs_status"] == "BLOCKED_PENDING_LECTURER_APPROVAL"
    assert res["lwqs_status"] == "NOT_AVAILABLE"
    assert res["qsd_status"] == "NOT_AVAILABLE"
    assert res["scenario_quality_scores"][0]["wqs"] == "NOT_AVAILABLE"


# -----------------------------------------------------------------------------
# 9.2 Aggregation & Validation Tests
# -----------------------------------------------------------------------------
def _make_synthetic_group_dir(base_dir: Path, group_id: str = "GRP-01", include_runs: int = 25) -> Path:
    g_dir = base_dir / group_id
    g_dir.mkdir(parents=True, exist_ok=True)
    runs = []
    scenarios = ["SCN-E0-BASE", "SCN-E1-ACC", "SCN-E2-COMP", "SCN-E3-CONS", "SCN-E4-TIME"]
    for scn in scenarios:
        for r_num in range(1, 6):
            if len(runs) >= include_runs:
                break
            r_dir = g_dir / scn / f"run_{r_num:02d}"
            r_dir.mkdir(parents=True, exist_ok=True)
            for fname in ("ground_truth_manifest.json", "injected_dataset.json", "valid_output.json", "quarantine_output.json", "execution_log.txt"):
                (r_dir / fname).write_text("{}", encoding="utf-8")
            (r_dir / "run_manifest.json").write_text(json.dumps({"execution_status": "COMPLETED"}), encoding="utf-8")

            is_e0 = (scn == "SCN-E0-BASE")
            rec = {
                "experiment_id": f"{group_id}-{scn}",
                "group_id": group_id,
                "scenario_id": scn,
                "dataset_id": f"DS-{group_id}",
                "run_number": r_num,
                "batch_id": f"BATCH-{group_id}-{scn}-R{r_num:02d}",
                "input_checksum_sha256": "deadbeef" * 8,
                "input_records": 500,
                "valid_records": 500 if is_e0 else 450,
                "invalid_records": 0 if is_e0 else 50,
                "processing_duration_seconds": 0.01,
                "per_record_latency_ms": 0.02,
                "timeliness_summary": {"sla_breach_count": 75 if scn == "SCN-E4-TIME" else 0},
                "execution_status": {"evaluation_valid": True},
                "ground_truth_comparison": {
                    "record_level_evaluation": {
                        "conservation_valid": True,
                        "confusion_matrix": {"true_positives": 0 if is_e0 else 50, "false_positives": 0, "true_negatives": 500 if is_e0 else 425, "false_negatives": 0 if is_e0 else 25},
                        "metrics": {
                            "precision": None if is_e0 else 1.0,
                            "recall": None if is_e0 else 0.6667,
                            "f1_score": None if is_e0 else 0.8,
                            "accuracy": 1.0 if is_e0 else 0.95,
                            "specificity_tnr": 1.0,
                            "false_positive_rate": 0.0,
                            "detection_rate": None if is_e0 else 0.6667,
                            "quarantine_rate_percent": 0.0 if is_e0 else 10.0,
                        },
                        "by_dimension": {"E1": {"total": 0}, "E2": {"total": 50 if scn == "SCN-E2-COMP" else 0}, "E3": {"total": 0}, "E4": {"total": 0}},
                    }
                },
                "dataset_level_reconciliation": {"expected_count": 500, "observed_count": 500, "omission_count": 0, "completeness_rate": 1.0},
                "output_locations": {"result_json": str(r_dir / "experiment_result.json")},
            }
            (r_dir / "experiment_result.json").write_text(json.dumps(rec), encoding="utf-8")
            runs.append(rec)

    (g_dir / "experiment_results.json").write_text(json.dumps(runs), encoding="utf-8")
    return g_dir


def test_aggregation_validation_exclusions_and_cross_group(tmp_path):
    assert compute_numeric_stats([None, None])["mean"] is None

    # Inject duplicate, failed, bad conservation, and checksum mismatch into synthetic group
    results_root = tmp_path / "results"
    g1_dir = _make_synthetic_group_dir(results_root, "GRP-01", include_runs=24)  # 1 missing run (E4 run_05)
    raw = json.loads((g1_dir / "experiment_results.json").read_text(encoding="utf-8"))
    # Duplicate E1 run_01
    raw.append(dict(raw[5]))
    # Mark E2 run_02 failed manifest & corrupt E3 run_03 checksum
    (g1_dir / "SCN-E2-COMP" / "run_02" / "run_manifest.json").write_text(json.dumps({"execution_status": "FAILED"}), encoding="utf-8")
    raw[17]["input_checksum_sha256"] = "tampered_sha"
    raw[18]["ground_truth_comparison"]["record_level_evaluation"]["conservation_valid"] = False
    (g1_dir / "experiment_results.json").write_text(json.dumps(raw), encoding="utf-8")

    agg = aggregate_single_group(g1_dir)
    assert agg["excluded_runs_count"] == 4
    assert agg["missing_runs_count"] == 4  # E2 run_02, E3 run_03, E3 run_04, and E4 run_05
    assert agg["valid_runs_count"] == 21
    assert agg["checksum_consistent"] is False

    # Cross-group with 1 available + 6 missing
    multi = aggregate_multiple_groups(results_root)
    assert multi["available_groups"] == ["GRP-01"]
    assert multi["missing_groups"] == ["GRP-02", "GRP-03", "GRP-04", "GRP-05", "GRP-06", "GRP-07"]
    assert multi["all_175_runs_complete"] is False


# -----------------------------------------------------------------------------
# 9.3 Visualization & Safety Tests
# -----------------------------------------------------------------------------
def test_visualization_rules_and_valid_fixture_plots(tmp_path):
    results_root = tmp_path / "results"
    g1_dir = _make_synthetic_group_dir(results_root, "GRP-01", include_runs=25)
    agg = aggregate_single_group(g1_dir)
    score_blocked = evaluate_group_quality_scores("GRP-01", agg, config_path=DEFAULT_QUALITY_SCORE_CONFIG)

    figs_dir = tmp_path / "figs"
    viz = generate_group_visualizations(agg, score_blocked, figs_dir)
    assert Path(viz["generated_charts"]["scenario_comparison"]["png"]).exists()
    assert Path(viz["generated_charts"]["repetition_variation"]["png"]).exists()
    assert "wqs_comparison" in viz["skipped_charts"]
    assert "longitudinal_trend" in viz["skipped_charts"]
    assert not (figs_dir / "wqs_comparison.png").exists()
    assert not (figs_dir / "longitudinal_trend.png").exists()

    # Verify E0 Precision is kept null (not plotted as zero) in exported chart JSON
    chart_json = json.loads(Path(viz["generated_charts"]["scenario_comparison"]["json"]).read_text(encoding="utf-8"))
    e0_prec = [r for r in chart_json["rows"] if r["scenario_id"] == "SCN-E0-BASE" and r["metric"] == "precision"]
    assert len(e0_prec) == 1 and e0_prec[0]["mean"] is None

    # Refuses plotting invalid/blocked scores directly
    with pytest.raises(ValueError, match="Refusing to plot WQS"):
        plot_wqs_comparison(score_blocked, figs_dir)
    with pytest.raises(ValueError, match="Refusing to plot LWQS/QSD"):
        plot_longitudinal_trend(score_blocked, figs_dir)

    # Valid WQS and longitudinal series fixtures CAN plot cleanly
    blocks = [
        TemporalBlockObservation(1, "2026-11-22T10:00:00Z", {"S": SourceBlockCounts(95, 100, 98, 100)}),
        TemporalBlockObservation(2, "2026-11-22T10:01:00Z", {"S": SourceBlockCounts(90, 100, 95, 100)}),
    ]
    series = compute_longitudinal_series(blocks, m=2, beta=5.0, w_a=0.7, w_c=0.3)
    valid_score_payload = {
        "group_id": "GRP-01",
        "wqs_status": "COMPUTED",
        "lwqs_status": "COMPUTED",
        "scenario_quality_scores": [{"scenario_id": "SCN-E0-BASE", "wqs": 0.96}],
        "longitudinal_series": series,
    }
    valid_figs = tmp_path / "valid_figs"
    assert Path(plot_wqs_comparison(valid_score_payload, valid_figs)["png"]).exists()
    assert Path(plot_longitudinal_trend(valid_score_payload, valid_figs)["png"]).exists()


# -----------------------------------------------------------------------------
# 9.4 Real GRP-01 Integration Test (Non-Destructive over Task 8.4.2 Artifacts)
# -----------------------------------------------------------------------------
def test_real_grp01_analysis_without_modifying_task_8_4_2_artifacts(tmp_path):
    grp01_results_dir = PROJECT_ROOT / "experiments" / "results" / "GRP-01"
    assert (grp01_results_dir / "experiment_results.json").exists(), "Task 8.4.2 GRP-01 results required"

    before_hashes = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(grp01_results_dir.rglob("*"))
        if p.is_file() and "analysis" not in p.parts
    }

    out_dir = tmp_path / "uas_sandbox" / "07-QUALITY-SCORE" / "GRP-01"
    manifest = analyze_group_experiment_evidence(
        group_id="GRP-01",
        results_dir=grp01_results_dir,
        output_dir=out_dir,
    )

    assert manifest["group_id"] == "GRP-01"
    assert manifest["included_runs_count"] == 25
    assert manifest["excluded_runs_count"] == 0
    assert manifest["missing_runs_count"] == 0
    assert manifest["wqs_status"] == "BLOCKED_PENDING_LECTURER_APPROVAL"
    assert manifest["lwqs_status"] == "NOT_AVAILABLE"
    assert manifest["qsd_status"] == "NOT_AVAILABLE"

    assert (out_dir / "scenario_statistics.csv").exists()
    assert (out_dir / "quality_score_results.json").exists()
    assert (out_dir / "quality_score_summary.csv").exists()
    assert (out_dir / "score_manifest.json").exists()
    assert (out_dir / "figures" / "scenario_comparison.png").exists()
    assert (out_dir / "figures" / "repetition_variation.png").exists()
    assert not (out_dir / "figures" / "longitudinal_trend.png").exists()

    # Check CSV preserves N/A on E0 precision/recall/f1
    with open(out_dir / "scenario_statistics.csv", encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    e0_recall = [r for r in csv_rows if r["scenario_id"] == "SCN-E0-BASE" and r["metric"] == "recall"][0]
    assert e0_recall["mean"] == "N/A"

    # Verify original Task 8.4.2 files in experiments/results/GRP-01 are completely unchanged
    after_hashes = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(grp01_results_dir.rglob("*"))
        if p.is_file() and "analysis" not in p.parts
    }
    assert before_hashes == after_hashes
