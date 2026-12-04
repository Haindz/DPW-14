"""Publication-quality Matplotlib Visualization Generator for CampusFlow UAS.

Visualization Rules Enforced (Task 8.4.3 Section 6.2):
1. Generate charts strictly from validated statistical/score outputs.
2. Never plot undefined (None / N/A) metrics as zero.
3. Explicitly separate Data Quality Dimension observations from Validator
   Classification Performance metrics.
4. Never plot WQS comparison, LWQS trend, or QSD trend when their weights or
   temporal observations are unapproved / invalid / unavailable.
5. Export companion CSV & JSON source data for every generated PNG chart so
   every figure is reproducible from stored data.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .aggregate_results import EXPECTED_SCENARIOS, SCENARIO_SHORT_CODE

DEFAULT_DPI = 200


def _write_chart_data(data_rows: List[Dict[str, Any]], meta: Dict[str, Any], base_path_no_ext: Path) -> Dict[str, str]:
    """Export underlying chart data in both JSON and CSV formats."""
    base_path_no_ext.parent.mkdir(parents=True, exist_ok=True)
    json_path = Path(f"{base_path_no_ext}.json")
    csv_path = Path(f"{base_path_no_ext}.csv")

    json_payload = {
        "chart_metadata": meta,
        "rows": data_rows,
    }
    json_path.write_text(json.dumps(json_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if data_rows:
        fieldnames = list(data_rows[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in data_rows:
                writer.writerow({k: ("N/A" if v is None else v) for k, v in row.items()})
    else:
        csv_path.write_text("", encoding="utf-8")

    return {"json": str(json_path), "csv": str(csv_path)}


def plot_scenario_comparison(
    aggregated_group: Dict[str, Any],
    figures_dir: Path,
) -> Dict[str, Any]:
    """Generate two-panel scenario comparison across E0-E4 (Observed DQ vs Validator Performance).

    Left panel: Observed Data Quality Dimension metrics (Completeness Eq.3, Content Completeness Eq.2,
    Post-Quarantine Purity). Right panel: Validator Classification Metrics (Precision, Recall, F1,
    Confusion-Matrix Accuracy) with undefined E0 values left unplotted and annotated as N/A.
    """
    group_id = aggregated_group["group_id"]
    scn_stats = aggregated_group.get("scenario_statistics", {})
    ordered_scns = [s for s in EXPECTED_SCENARIOS if s in scn_stats]
    if not ordered_scns:
        raise ValueError(f"No validated scenario statistics available for group '{group_id}'")

    labels = [SCENARIO_SHORT_CODE.get(s, s) for s in ordered_scns]
    x = np.arange(len(labels))

    dq_metrics = [
        ("completeness_rate", "Completeness (Eq.3: obs/exp)", "#1f77b4"),
        ("content_completeness_ratio", "Content Completeness (Eq.2)", "#17becf"),
        ("post_quarantine_purity", "Post-Quarantine Clean Purity", "#2ca02c"),
    ]
    val_metrics = [
        ("precision", "Validator Precision", "#ff7f0e"),
        ("recall", "Validator Recall", "#d62728"),
        ("f1_score", "Validator F1", "#9467bd"),
        ("confusion_matrix_accuracy", "Classifier Decision Acc.", "#8c564b"),
    ]

    chart_rows: List[Dict[str, Any]] = []
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=DEFAULT_DPI)

    # Panel A: Data Quality Dimension Observations
    ax0 = axes[0]
    width0 = 0.25
    for idx, (m_key, m_label, color) in enumerate(dq_metrics):
        means = []
        valid_positions = []
        for s_idx, scn_id in enumerate(ordered_scns):
            stat = scn_stats[scn_id]["data_quality_observations"].get(m_key, {})
            val = stat.get("mean")
            chart_rows.append({
                "group_id": group_id,
                "panel": "data_quality_dimensions",
                "scenario_id": scn_id,
                "scenario_code": labels[s_idx],
                "metric": m_key,
                "mean": val,
                "std": stat.get("std"),
                "count": stat.get("count", 0),
            })
            if val is not None:
                valid_positions.append(s_idx + (idx - 1) * width0)
                means.append(float(val))
        if valid_positions:
            ax0.bar(valid_positions, means, width=width0, label=m_label, color=color, alpha=0.9)

    ax0.set_title(f"{group_id}: Observed Data Quality Metrics (Mean across valid runs)")
    ax0.set_xlabel("Experiment Scenario")
    ax0.set_ylabel("Normalized Ratio [0.0 – 1.0]")
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels)
    ax0.set_ylim(0.0, 1.12)
    ax0.grid(axis="y", linestyle="--", alpha=0.4)
    ax0.legend(loc="lower left", fontsize=8)

    # Panel B: Validator Classification Performance
    ax1 = axes[1]
    width1 = 0.19
    na_annotated_positions: set[int] = set()
    for idx, (m_key, m_label, color) in enumerate(val_metrics):
        means = []
        valid_positions = []
        for s_idx, scn_id in enumerate(ordered_scns):
            stat = scn_stats[scn_id]["validator_performance_metrics"].get(m_key, {})
            val = stat.get("mean")
            chart_rows.append({
                "group_id": group_id,
                "panel": "validator_performance",
                "scenario_id": scn_id,
                "scenario_code": labels[s_idx],
                "metric": m_key,
                "mean": val,
                "std": stat.get("std"),
                "count": stat.get("count", 0),
            })
            if val is not None:
                valid_positions.append(s_idx + (idx - 1.5) * width1)
                means.append(float(val))
            else:
                na_annotated_positions.add(s_idx)
        if valid_positions:
            ax1.bar(valid_positions, means, width=width1, label=m_label, color=color, alpha=0.9)

    # Annotate undefined metrics cleanly instead of plotting zeros
    for s_idx in sorted(na_annotated_positions):
        scn_id = ordered_scns[s_idx]
        rec_val = scn_stats[scn_id]["validator_performance_metrics"].get("recall", {}).get("mean")
        note_text = (
            "P/R/F1: N/A\n(No faults injected)"
            if rec_val is None
            else "P & F1: N/A\n(TP+FP=0; Recall=0.0)"
        )
        ax1.text(
            s_idx - 0.12,
            0.04,
            note_text,
            ha="center",
            va="bottom",
            fontsize=6.8,
            color="#444444",
            bbox={"boxstyle": "round,pad=0.2", "facecolor": "#f5f5f5", "edgecolor": "#cccccc"},
        )

    ax1.set_title(f"{group_id}: Validator Detection Performance (N/A Omitted)")
    ax1.set_xlabel("Experiment Scenario")
    ax1.set_ylabel("Score [0.0 – 1.0]")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0.0, 1.12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(loc="upper right", fontsize=8)

    fig.suptitle(f"CampusFlow UAS — {group_id} Scenario Comparison (Validation-Boundary Mode)", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    figures_dir.mkdir(parents=True, exist_ok=True)
    png_path = figures_dir / "scenario_comparison.png"
    fig.savefig(png_path, dpi=DEFAULT_DPI)
    plt.close(fig)

    data_paths = _write_chart_data(
        chart_rows,
        meta={
            "chart_id": "scenario_comparison",
            "group_id": group_id,
            "title": "Scenario Comparison (Observed Data Quality vs Validator Performance)",
            "generated_from_valid_runs_only": True,
            "undefined_policy": "omitted_never_zero",
        },
        base_path_no_ext=figures_dir / "scenario_comparison_data",
    )

    return {"png": str(png_path), **data_paths}


def plot_repetition_variation(
    aggregated_group: Dict[str, Any],
    figures_dir: Path,
) -> Dict[str, Any]:
    """Plot Mean +/- Std across 5 repetitions per scenario for key observed & validator metrics."""
    group_id = aggregated_group["group_id"]
    scn_stats = aggregated_group.get("scenario_statistics", {})
    ordered_scns = [s for s in EXPECTED_SCENARIOS if s in scn_stats]
    if not ordered_scns:
        raise ValueError(f"No validated scenario statistics available for group '{group_id}'")

    labels = [SCENARIO_SHORT_CODE.get(s, s) for s in ordered_scns]
    x = np.arange(len(labels))

    series_specs = [
        ("data_quality_observations", "completeness_rate", "Completeness (Eq.3)", "#1f77b4", "o"),
        ("data_quality_observations", "post_quarantine_purity", "Post-Quarantine Purity", "#2ca02c", "s"),
        ("validator_performance_metrics", "recall", "Validator Recall (N/A on E0)", "#d62728", "^"),
        ("validator_performance_metrics", "quarantine_rate_percent", "Quarantine Rate (% / 100)", "#ff7f0e", "D"),
    ]

    chart_rows: List[Dict[str, Any]] = []
    fig, ax = plt.subplots(figsize=(10.0, 5.2), dpi=DEFAULT_DPI)

    for bucket, metric_key, label_txt, color, marker in series_specs:
        xs: List[float] = []
        ys: List[float] = []
        errs: List[float] = []
        scale = 0.01 if metric_key == "quarantine_rate_percent" else 1.0
        for s_idx, scn_id in enumerate(ordered_scns):
            stat = scn_stats[scn_id][bucket].get(metric_key, {})
            m_val = stat.get("mean")
            s_val = stat.get("std")
            chart_rows.append({
                "group_id": group_id,
                "scenario_id": scn_id,
                "scenario_code": labels[s_idx],
                "metric": metric_key,
                "mean": m_val,
                "std": s_val,
                "min": stat.get("min"),
                "max": stat.get("max"),
                "count": stat.get("count", 0),
                "scale_applied_on_plot": scale,
            })
            if m_val is not None:
                xs.append(float(s_idx))
                ys.append(float(m_val) * scale)
                errs.append(float(s_val or 0.0) * scale)
        if xs:
            ax.errorbar(
                xs,
                ys,
                yerr=errs,
                fmt=f"-{marker}",
                capsize=4,
                label=label_txt,
                color=color,
                linewidth=1.6,
                markersize=6,
            )

    ax.axhline(0.10, color="#888888", linestyle=":", linewidth=1.1, label="DAG 10% Quarantine Branch Gate (0.10)")
    ax.set_title(f"{group_id}: 5-Repetition Mean & Sample Std (ddof=1) Across E0–E4")
    ax.set_xlabel("Experiment Scenario")
    ax.set_ylabel("Ratio [0.0 – 1.0] (Quarantine Rate Scaled /100)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(-0.04, 1.12)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()

    figures_dir.mkdir(parents=True, exist_ok=True)
    png_path = figures_dir / "repetition_variation.png"
    fig.savefig(png_path, dpi=DEFAULT_DPI)
    plt.close(fig)

    data_paths = _write_chart_data(
        chart_rows,
        meta={
            "chart_id": "repetition_variation",
            "group_id": group_id,
            "title": "5-Repetition Mean and Std (ddof=1) Across Scenarios",
            "undefined_policy": "omitted_never_zero",
        },
        base_path_no_ext=figures_dir / "repetition_variation_data",
    )

    return {"png": str(png_path), **data_paths}


def plot_wqs_comparison(
    score_results: Dict[str, Any],
    figures_dir: Path,
) -> Dict[str, Any]:
    """Generate WQS comparison chart ONLY when valid approved WQS scores exist."""
    if score_results.get("wqs_status") != "COMPUTED":
        raise ValueError(
            f"Refusing to plot WQS comparison: status={score_results.get('wqs_status')!r} "
            "(never plot blocked/fabricated WQS)"
        )
    rows = [
        r for r in score_results.get("scenario_quality_scores", [])
        if isinstance(r.get("wqs"), (int, float))
    ]
    if not rows:
        raise ValueError("No valid numeric WQS entries available to plot")

    group_id = score_results.get("group_id", "GROUP")
    labels = [SCENARIO_SHORT_CODE.get(r["scenario_id"], r["scenario_id"]) for r in rows]
    vals = [float(r["wqs"]) for r in rows]

    fig, ax = plt.subplots(figsize=(8.5, 4.6), dpi=DEFAULT_DPI)
    ax.bar(np.arange(len(labels)), vals, color="#2ca02c", width=0.5)
    ax.set_title(f"{group_id}: Weighted Quality Score (WQS, Eq. 7)")
    ax.set_xlabel("Scenario")
    ax.set_ylabel("WQS [0.0 – 1.0]")
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels)
    ax.set_ylim(0.0, 1.08)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()

    figures_dir.mkdir(parents=True, exist_ok=True)
    png_path = figures_dir / "wqs_comparison.png"
    fig.savefig(png_path, dpi=DEFAULT_DPI)
    plt.close(fig)

    data_paths = _write_chart_data(
        rows,
        meta={"chart_id": "wqs_comparison", "group_id": group_id, "formula": "Eq. (7)"},
        base_path_no_ext=figures_dir / "wqs_comparison_data",
    )
    return {"png": str(png_path), **data_paths}


def plot_longitudinal_trend(
    score_results: Dict[str, Any],
    figures_dir: Path,
) -> Dict[str, Any]:
    """Generate LWQS and QSD trend charts ONLY when valid chronological series exists."""
    if score_results.get("lwqs_status") != "COMPUTED" or not score_results.get("longitudinal_series"):
        raise ValueError(
            f"Refusing to plot LWQS/QSD trend: status={score_results.get('lwqs_status')!r} "
            "(temporal inputs are invalid/unavailable)"
        )
    series: List[Dict[str, Any]] = score_results["longitudinal_series"]
    group_id = score_results.get("group_id", "GROUP")

    xs = [int(item["block_index"]) for item in series]
    wqs_vals = [float(item["wqs"]) for item in series]
    lwqs_x = [int(item["block_index"]) for item in series if item.get("lwqs") is not None]
    lwqs_y = [float(item["lwqs"]) for item in series if item.get("lwqs") is not None]
    qsd_vals = [float(item["qsd"]) for item in series]

    fig, (ax0, ax1) = plt.subplots(2, 1, figsize=(10.0, 6.8), dpi=DEFAULT_DPI, sharex=True)
    ax0.plot(xs, wqs_vals, "-o", label="WQS (Eq. 7)", color="#1f77b4")
    if lwqs_x:
        ax0.plot(lwqs_x, lwqs_y, "-s", label="LWQS (Eq. 8)", color="#2ca02c")
    ax0.set_title(f"{group_id}: WQS & Longitudinal WQS Over Chronological Blocks")
    ax0.set_ylabel("Quality Score [0.0 – 1.0]")
    ax0.set_ylim(0.0, 1.08)
    ax0.grid(True, linestyle="--", alpha=0.4)
    ax0.legend(loc="best")

    ax1.axhline(0.0, color="#666666", linestyle="--", linewidth=1.0)
    ax1.plot(xs, qsd_vals, "-^", label="QSD (Eq. 6)", color="#d62728")
    ax1.set_title(f"{group_id}: Quality Score Delta (QSD)")
    ax1.set_xlabel("Chronological Block Index j")
    ax1.set_ylabel("QSD [-1.0 – 1.0]")
    ax1.grid(True, linestyle="--", alpha=0.4)
    ax1.legend(loc="best")

    fig.tight_layout()
    figures_dir.mkdir(parents=True, exist_ok=True)
    png_path = figures_dir / "longitudinal_trend.png"
    fig.savefig(png_path, dpi=DEFAULT_DPI)
    plt.close(fig)

    export_rows = [
        {
            "block_index": item["block_index"],
            "timestamp": item["timestamp"],
            "wqs": item["wqs"],
            "lwqs": item["lwqs"],
            "qsd": item["qsd"],
        }
        for item in series
    ]
    data_paths = _write_chart_data(
        export_rows,
        meta={"chart_id": "longitudinal_trend", "group_id": group_id},
        base_path_no_ext=figures_dir / "longitudinal_trend_data",
    )
    return {"png": str(png_path), **data_paths}


def generate_group_visualizations(
    aggregated_group: Dict[str, Any],
    score_results: Optional[Dict[str, Any]],
    figures_dir: Path,
) -> Dict[str, Any]:
    """Generate only graphs whose underlying metrics & temporal semantics are valid."""
    generated: Dict[str, Any] = {}
    skipped: Dict[str, str] = {}

    generated["scenario_comparison"] = plot_scenario_comparison(aggregated_group, figures_dir)
    generated["repetition_variation"] = plot_repetition_variation(aggregated_group, figures_dir)

    if score_results and score_results.get("wqs_status") == "COMPUTED":
        generated["wqs_comparison"] = plot_wqs_comparison(score_results, figures_dir)
    else:
        skipped["wqs_comparison"] = (
            score_results.get("wqs_blocking_reason")
            if score_results
            else "No approved WQS scores supplied."
        )

    if score_results and score_results.get("lwqs_status") == "COMPUTED" and score_results.get("longitudinal_series"):
        generated["longitudinal_trend"] = plot_longitudinal_trend(score_results, figures_dir)
    else:
        skipped["longitudinal_trend"] = (
            score_results.get("longitudinal_blocking_reason")
            if score_results
            else "Longitudinal temporal observations not available."
        )

    return {
        "figures_dir": str(figures_dir),
        "generated_charts": generated,
        "skipped_charts": skipped,
    }
