"""Quality Score Engine (WQS, LWQS, QSD) following Peixoto et al. (2025).

Reference:
    Peixoto, T.; Oliveira, O.; Costa e Silva, E.; Oliveira, B.; Ribeiro, F.
    "A Data Quality Pipeline for Industrial Environments: Architecture and
    Implementation", Computers 2025, 14, 241 (Equations 1-8, pp. 5-7).

Design Principles (Task 8.4.3 Scope & Audit Lock):
1. Pure mathematical interfaces (`compute_wqs`, `compute_lwqs`, `compute_qsd`,
   `compute_longitudinal_series`) strictly implement Equations (6), (7), and (8)
   with full internal floating-point precision, weight-normalization checks,
   and strict monotonic temporal ordering validation.
2. Production score evaluation (`evaluate_group_quality_scores`) reads
   `experiments/configs/quality_score_config.json`. While `approval_status`
   is `PENDING_LECTURER_APPROVAL` (or weights / m / beta are unapproved / null,
   or chronological temporal observations are absent), it NEVER invents
   weights or substitutes classifier metrics or repeatability order as time:
   it outputs explicit `BLOCKED_PENDING_LECTURER_APPROVAL` and `NOT_AVAILABLE`
   records with traceable provenance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUALITY_SCORE_CONFIG = PROJECT_ROOT / "experiments" / "configs" / "quality_score_config.json"
FORMULA_VERSION = "peixoto2025-v1"
WEIGHT_TOL = 1e-9


@dataclass(frozen=True)
class SourceBlockCounts:
    """Data-quality dimension counts for one source `s` within temporal block `j`.

    Paper notation (Peixoto et al. 2025, pp. 6-7):
      - accurate_count (a_j^s): accurate values/records in block j
      - observed_count (n_j^s): observed rows/values in block j
      - complete_rows_count (c_j^s): rows with no missing values in block j
      - expected_count (e_j^s): expected rows for source s in block j
    """

    accurate_count: float
    observed_count: float
    complete_rows_count: float
    expected_count: float

    def __post_init__(self) -> None:
        for name, val in (
            ("accurate_count", self.accurate_count),
            ("observed_count", self.observed_count),
            ("complete_rows_count", self.complete_rows_count),
            ("expected_count", self.expected_count),
        ):
            if val is None or isinstance(val, bool) or not isinstance(val, (int, float)) or math.isnan(float(val)) or math.isinf(float(val)):
                raise ValueError(f"Invalid numeric value for {name}: {val!r}")
        if self.observed_count <= 0:
            raise ValueError(f"observed_count (n_j^s) must be > 0, got {self.observed_count}")
        if self.expected_count <= 0:
            raise ValueError(f"expected_count (e_j^s) must be > 0, got {self.expected_count}")
        if self.accurate_count < 0 or self.accurate_count > self.observed_count:
            raise ValueError(
                f"accurate_count ({self.accurate_count}) must be within [0, observed_count ({self.observed_count})]"
            )
        if self.complete_rows_count < 0 or self.complete_rows_count > self.expected_count:
            raise ValueError(
                f"complete_rows_count ({self.complete_rows_count}) must be within [0, expected_count ({self.expected_count})]"
            )


@dataclass(frozen=True)
class TemporalBlockObservation:
    """One chronologically positioned block `j` with per-source counts."""

    block_index: int
    timestamp: str
    sources: Dict[str, SourceBlockCounts]

    def __post_init__(self) -> None:
        if isinstance(self.block_index, bool) or not isinstance(self.block_index, int) or self.block_index < 1:
            raise ValueError(f"block_index j must be an integer >= 1, got {self.block_index!r}")
        if not self.sources:
            raise ValueError("TemporalBlockObservation.sources cannot be empty")
        _parse_iso_timestamp(self.timestamp)


def _parse_iso_timestamp(ts: str) -> datetime:
    if not isinstance(ts, str) or not ts.strip():
        raise ValueError(f"Timestamp must be a non-empty ISO-8601 string, got {ts!r}")
    normalized = ts.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 timestamp '{ts}': {exc}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp '{ts}' must include timezone (e.g. UTC 'Z' or '+00:00')")
    return dt


def validate_weights(
    w_a: float,
    w_c: float,
    source_weights_a: Dict[str, float],
    source_weights_c: Dict[str, float],
    source_ids: Iterable[str],
) -> None:
    """Validate global dimension weights (w_a + w_c = 1) and source-level weights."""
    for name, val in (("w_a", w_a), ("w_c", w_c)):
        if val is None or isinstance(val, bool) or not isinstance(val, (int, float)) or math.isnan(float(val)):
            raise ValueError(f"Weight {name} must be a valid float, got {val!r}")
        if val < 0.0 or val > 1.0:
            raise ValueError(f"Weight {name} must be in [0, 1], got {val}")
    if abs((float(w_a) + float(w_c)) - 1.0) > WEIGHT_TOL:
        raise ValueError(f"Global weights w_a + w_c must sum to 1.0, got {w_a} + {w_c} = {w_a + w_c}")

    expected_sources = set(source_ids)
    if not expected_sources:
        raise ValueError("At least one source id is required")

    for label, sw_map in (("source_weights_a", source_weights_a), ("source_weights_c", source_weights_c)):
        if set(sw_map.keys()) != expected_sources:
            raise ValueError(
                f"{label} keys {sorted(sw_map.keys())} do not match observation sources {sorted(expected_sources)}"
            )
        total = 0.0
        for s_id, s_w in sw_map.items():
            if s_w is None or isinstance(s_w, bool) or not isinstance(s_w, (int, float)) or math.isnan(float(s_w)):
                raise ValueError(f"{label}[{s_id}] must be a valid float, got {s_w!r}")
            if s_w < 0.0 or s_w > 1.0:
                raise ValueError(f"{label}[{s_id}] must be in [0, 1], got {s_w}")
            total += float(s_w)
        if abs(total - 1.0) > WEIGHT_TOL:
            raise ValueError(f"{label} weights must sum to 1.0, got {total}")


def validate_temporal_sequence(observations: Sequence[TemporalBlockObservation]) -> List[TemporalBlockObservation]:
    """Validate strict chronological and index monotonicity of temporal observations."""
    obs_list = list(observations)
    if not obs_list:
        raise ValueError("Temporal observation sequence cannot be empty")

    source_keys = set(obs_list[0].sources.keys())
    prev_idx: Optional[int] = None
    prev_dt: Optional[datetime] = None

    for obs in obs_list:
        cur_dt = _parse_iso_timestamp(obs.timestamp)
        if set(obs.sources.keys()) != source_keys:
            raise ValueError(
                f"Inconsistent source set at block j={obs.block_index}: expected {sorted(source_keys)}, got {sorted(obs.sources.keys())}"
            )
        if prev_idx is not None and obs.block_index <= prev_idx:
            raise ValueError(
                f"block_index must be strictly increasing (j_prev={prev_idx}, j_cur={obs.block_index})"
            )
        if prev_dt is not None and cur_dt <= prev_dt:
            raise ValueError(
                f"Timestamps must be strictly chronological ({prev_dt.isoformat()} -> {cur_dt.isoformat()} rejected)"
            )
        prev_idx = obs.block_index
        prev_dt = cur_dt

    return obs_list


def compute_wqs(
    observation: TemporalBlockObservation,
    w_a: float,
    w_c: float,
    source_weights_a: Optional[Dict[str, float]] = None,
    source_weights_c: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Compute Peixoto et al. (2025) Eq. (7) Weighted Quality Score (WQS_j).

    Eq. (7):
        WQS_j = w_a * sum_{s in S}(w_a^s * (a_j^s / n_j^s))
              + w_c * sum_{s in S}(w_c^s * (c_j^s / e_j^s))
    """
    source_ids = list(observation.sources.keys())
    if source_weights_a is None:
        if len(source_ids) != 1:
            raise ValueError("Explicit source_weights_a required when multiple sources are present")
        source_weights_a = {source_ids[0]: 1.0}
    if source_weights_c is None:
        if len(source_ids) != 1:
            raise ValueError("Explicit source_weights_c required when multiple sources are present")
        source_weights_c = {source_ids[0]: 1.0}

    validate_weights(w_a, w_c, source_weights_a, source_weights_c, source_ids)

    acc_weighted_sum = 0.0
    comp_weighted_sum = 0.0
    source_breakdown: Dict[str, Dict[str, float]] = {}

    for s_id, counts in observation.sources.items():
        acc_ratio = counts.accurate_count / counts.observed_count
        comp_ratio = counts.complete_rows_count / counts.expected_count
        w_as = float(source_weights_a[s_id])
        w_cs = float(source_weights_c[s_id])
        acc_weighted_sum += w_as * acc_ratio
        comp_weighted_sum += w_cs * comp_ratio
        source_breakdown[s_id] = {
            "a_j_s": float(counts.accurate_count),
            "n_j_s": float(counts.observed_count),
            "c_j_s": float(counts.complete_rows_count),
            "e_j_s": float(counts.expected_count),
            "accuracy_ratio": acc_ratio,
            "completeness_ratio": comp_ratio,
            "w_a_s": w_as,
            "w_c_s": w_cs,
        }

    wqs_exact = float(w_a) * acc_weighted_sum + float(w_c) * comp_weighted_sum

    return {
        "block_index": observation.block_index,
        "timestamp": observation.timestamp,
        "formula": "Eq. (7) Peixoto et al. (2025), p. 7",
        "wqs": wqs_exact,
        "wqs_rounded": round(wqs_exact, 4),
        "accuracy_component": acc_weighted_sum,
        "completeness_component": comp_weighted_sum,
        "weights_used": {
            "w_a": float(w_a),
            "w_c": float(w_c),
            "source_weights_a": dict(source_weights_a),
            "source_weights_c": dict(source_weights_c),
        },
        "source_breakdown": source_breakdown,
    }


def compute_lwqs(
    observations: Sequence[TemporalBlockObservation],
    target_pos: int,
    m: int,
    beta: float,
    w_a: float,
    w_c: float,
    source_weights_a: Optional[Dict[str, float]] = None,
    source_weights_c: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Compute Peixoto et al. (2025) Eq. (8) Longitudinal Weighted Quality Score (LWQS_j).

    Eq. (8):
        LWQS_j = w_a * sum_{s in S}(w_a^s * sum_{k in K}(f_k * a_k^s) / sum_{k in K}(f_k * n_k^s))
               + w_c * sum_{s in S}(w_c^s * sum_{k in K}(f_k * c_k^s) / sum_{k in K}(f_k * e_k^s))
    where K = {j - m, ..., j - 1} (last m preceding blocks) and
        f_k = exp(-(j - k - 1) / beta),  beta > 0.
    """
    obs_list = validate_temporal_sequence(observations)
    if target_pos < 0 or target_pos >= len(obs_list):
        raise IndexError(f"target_pos {target_pos} out of range for {len(obs_list)} observations")
    if isinstance(m, bool) or not isinstance(m, int) or m < 1:
        raise ValueError(f"Historical window m must be an integer >= 1, got {m!r}")
    if beta is None or isinstance(beta, bool) or not isinstance(beta, (int, float)) or float(beta) <= 0.0:
        raise ValueError(f"Exponential decay parameter beta must be > 0, got {beta!r}")

    target_obs = obs_list[target_pos]
    source_ids = list(target_obs.sources.keys())
    if source_weights_a is None:
        if len(source_ids) != 1:
            raise ValueError("Explicit source_weights_a required when multiple sources are present")
        source_weights_a = {source_ids[0]: 1.0}
    if source_weights_c is None:
        if len(source_ids) != 1:
            raise ValueError("Explicit source_weights_c required when multiple sources are present")
        source_weights_c = {source_ids[0]: 1.0}

    validate_weights(w_a, w_c, source_weights_a, source_weights_c, source_ids)

    if target_pos == 0:
        return {
            "block_index": target_obs.block_index,
            "timestamp": target_obs.timestamp,
            "formula": "Eq. (8) Peixoto et al. (2025), p. 7",
            "status": "INITIAL_BLOCK_NO_HISTORY",
            "lwqs": None,
            "lwqs_rounded": None,
            "window_m": m,
            "beta": float(beta),
            "contributing_blocks": [],
        }

    start_pos = max(0, target_pos - m)
    history_slice = obs_list[start_pos:target_pos]
    j_block = target_obs.block_index

    contributing: List[Dict[str, Any]] = []
    decay_weights: List[Tuple[TemporalBlockObservation, float]] = []
    for k_obs in history_slice:
        # Distance uses block_index step from j_block so gaps or contiguous blocks follow exact Eq. (8)
        lag_blocks = j_block - k_obs.block_index - 1
        f_k = math.exp(-float(lag_blocks) / float(beta))
        decay_weights.append((k_obs, f_k))
        contributing.append({
            "block_index": k_obs.block_index,
            "timestamp": k_obs.timestamp,
            "lag_blocks_from_prev": lag_blocks,
            "decay_weight_fk": f_k,
        })

    acc_hist_sum = 0.0
    comp_hist_sum = 0.0
    for s_id in source_ids:
        num_a = sum(f_k * obs.sources[s_id].accurate_count for obs, f_k in decay_weights)
        den_a = sum(f_k * obs.sources[s_id].observed_count for obs, f_k in decay_weights)
        num_c = sum(f_k * obs.sources[s_id].complete_rows_count for obs, f_k in decay_weights)
        den_c = sum(f_k * obs.sources[s_id].expected_count for obs, f_k in decay_weights)
        if den_a <= 0.0 or den_c <= 0.0:
            raise ValueError(f"Zero weighted denominator for source '{s_id}' in LWQS computation")
        acc_hist_sum += float(source_weights_a[s_id]) * (num_a / den_a)
        comp_hist_sum += float(source_weights_c[s_id]) * (num_c / den_c)

    lwqs_exact = float(w_a) * acc_hist_sum + float(w_c) * comp_hist_sum

    return {
        "block_index": j_block,
        "timestamp": target_obs.timestamp,
        "formula": "Eq. (8) Peixoto et al. (2025), p. 7",
        "status": "COMPUTED",
        "lwqs": lwqs_exact,
        "lwqs_rounded": round(lwqs_exact, 4),
        "accuracy_historical_component": acc_hist_sum,
        "completeness_historical_component": comp_hist_sum,
        "window_m": m,
        "beta": float(beta),
        "contributing_blocks": contributing,
    }


def compute_qsd(j: int, wqs: Optional[float], lwqs: Optional[float]) -> Dict[str, Any]:
    """Compute Peixoto et al. (2025) Eq. (6) Quality Score Delta (QSD_j).

    Eq. (6), p. 6:
        QSD_j = WQS_j - LWQS_j   if j > 1
        QSD_j = 1                if j = 1
    Never substitutes WQS for unavailable LWQS when j > 1.
    """
    if isinstance(j, bool) or not isinstance(j, int) or j < 1:
        raise ValueError(f"Block index j must be an integer >= 1, got {j!r}")

    if j == 1:
        return {
            "block_index": 1,
            "formula": "Eq. (6) Peixoto et al. (2025), p. 6",
            "status": "INITIAL_BLOCK_CONVENTION_EQ6",
            "wqs_input": wqs,
            "lwqs_input": lwqs,
            "qsd": 1.0,
            "qsd_rounded": 1.0,
        }

    if wqs is None or math.isnan(float(wqs)):
        raise ValueError(f"Cannot compute QSD for j={j}: missing valid WQS input")
    if lwqs is None or math.isnan(float(lwqs)):
        raise ValueError(
            f"Cannot compute QSD for j={j}: missing valid LWQS input (never substitute WQS for unavailable LWQS)"
        )

    diff = float(wqs) - float(lwqs)
    return {
        "block_index": j,
        "formula": "Eq. (6) Peixoto et al. (2025), p. 6",
        "status": "COMPUTED",
        "wqs_input": float(wqs),
        "lwqs_input": float(lwqs),
        "qsd": diff,
        "qsd_rounded": round(diff, 4),
    }


def compute_longitudinal_series(
    observations: Sequence[TemporalBlockObservation],
    m: int,
    beta: float,
    w_a: float,
    w_c: float,
    source_weights_a: Optional[Dict[str, float]] = None,
    source_weights_c: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """Compute WQS, LWQS, and QSD across a validated chronologically ordered sequence."""
    obs_list = validate_temporal_sequence(observations)
    records: List[Dict[str, Any]] = []
    for idx, obs in enumerate(obs_list):
        wqs_res = compute_wqs(
            obs,
            w_a=w_a,
            w_c=w_c,
            source_weights_a=source_weights_a,
            source_weights_c=source_weights_c,
        )
        lwqs_res = compute_lwqs(
            obs_list,
            target_pos=idx,
            m=m,
            beta=beta,
            w_a=w_a,
            w_c=w_c,
            source_weights_a=source_weights_a,
            source_weights_c=source_weights_c,
        )
        qsd_res = compute_qsd(j=obs.block_index, wqs=wqs_res["wqs"], lwqs=lwqs_res["lwqs"])
        records.append({
            "block_index": obs.block_index,
            "timestamp": obs.timestamp,
            "wqs": wqs_res["wqs"],
            "wqs_rounded": wqs_res["wqs_rounded"],
            "lwqs": lwqs_res["lwqs"],
            "lwqs_rounded": lwqs_res["lwqs_rounded"],
            "lwqs_status": lwqs_res["status"],
            "qsd": qsd_res["qsd"],
            "qsd_rounded": qsd_res["qsd_rounded"],
            "qsd_status": qsd_res["status"],
            "wqs_detail": wqs_res,
            "lwqs_detail": lwqs_res,
            "qsd_detail": qsd_res,
        })
    return records


def load_quality_score_config(config_path: Path = DEFAULT_QUALITY_SCORE_CONFIG) -> Tuple[Dict[str, Any], str]:
    """Load quality score configuration JSON and return (dict, sha256_hex)."""
    raw_bytes = config_path.read_bytes()
    cfg_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    return json.loads(raw_bytes.decode("utf-8")), cfg_sha256


def evaluate_group_quality_scores(
    group_id: str,
    aggregated_group: Dict[str, Any],
    config_path: Path = DEFAULT_QUALITY_SCORE_CONFIG,
    temporal_observations: Optional[Sequence[TemporalBlockObservation]] = None,
) -> Dict[str, Any]:
    """Evaluate WQS, LWQS, and QSD for a group under strict governance gates.

    When `quality_score_config.json` is not `APPROVED` (e.g., `PENDING_LECTURER_APPROVAL`)
    or required weights / parameters are missing, WQS is explicitly marked
    `BLOCKED_PENDING_LECTURER_APPROVAL` and LWQS/QSD are marked `NOT_AVAILABLE`
    with exact blocking reasons—never generating fake or arbitrary scores.
    """
    cfg, cfg_sha256 = load_quality_score_config(config_path)
    approval_status = cfg.get("approval_status", "PENDING_LECTURER_APPROVAL")
    approved_params = cfg.get("approved_parameters", {})
    weights_cfg = approved_params.get("weights", {})
    global_w = weights_cfg.get("global_weights", {})
    w_a = global_w.get("w_a")
    w_c = global_w.get("w_c")
    window_m = approved_params.get("historical_window_m", {}).get("value")
    beta_val = approved_params.get("decay_parameter_beta", {}).get("value")

    weights_ready = (
        approval_status == "APPROVED"
        and weights_cfg.get("status") == "APPROVED"
        and isinstance(w_a, (int, float))
        and isinstance(w_c, (int, float))
    )
    longitudinal_params_ready = (
        weights_ready
        and isinstance(window_m, int)
        and window_m >= 1
        and isinstance(beta_val, (int, float))
        and float(beta_val) > 0.0
    )

    scenario_rows: List[Dict[str, Any]] = []
    scenario_stats = aggregated_group.get("scenario_statistics", {})

    for scn_id, scn_data in scenario_stats.items():
        dq_obs = scn_data.get("data_quality_observations", {})
        completeness_mean = dq_obs.get("completeness_rate", {}).get("mean")
        content_comp_mean = dq_obs.get("content_completeness_ratio", {}).get("mean")
        eq7_comp_mean = dq_obs.get("eq7_completeness_ratio", {}).get("mean")
        gt_purity_mean = dq_obs.get("post_quarantine_purity", {}).get("mean")

        if weights_ready and content_comp_mean is not None and gt_purity_mean is not None:
            # Explicit approved execution branch (for future lecturer sign-off)
            obs_block = TemporalBlockObservation(
                block_index=1,
                timestamp="2026-12-01T00:00:00Z",
                sources={
                    "default": SourceBlockCounts(
                        accurate_count=round(float(gt_purity_mean) * 500.0, 6),
                        observed_count=500.0,
                        complete_rows_count=round(float(eq7_comp_mean or completeness_mean or 0.0) * 500.0, 6),
                        expected_count=500.0,
                    )
                },
            )
            wqs_out = compute_wqs(obs_block, w_a=float(w_a), w_c=float(w_c))
            wqs_val: Any = wqs_out["wqs_rounded"]
            wqs_status = "COMPUTED"
        else:
            wqs_val = "NOT_AVAILABLE"
            wqs_status = "BLOCKED_PENDING_LECTURER_APPROVAL"

        scenario_rows.append({
            "group_id": group_id,
            "scenario_id": scn_id,
            "valid_runs": scn_data.get("valid_runs_count", 0),
            "observed_completeness_eq3_mean": completeness_mean,
            "observed_content_completeness_eq2_mean": content_comp_mean,
            "observed_eq7_completeness_mean": eq7_comp_mean,
            "observed_post_quarantine_purity_mean": gt_purity_mean,
            "wqs": wqs_val,
            "wqs_status": wqs_status,
            "lwqs": "NOT_AVAILABLE",
            "lwqs_status": (
                "NOT_AVAILABLE"
                if temporal_observations is None or not longitudinal_params_ready
                else "COMPUTED"
            ),
            "qsd": "NOT_AVAILABLE",
            "qsd_status": (
                "NOT_AVAILABLE"
                if temporal_observations is None or not longitudinal_params_ready
                else "COMPUTED"
            ),
        })

    longitudinal_series: Optional[List[Dict[str, Any]]] = None
    longitudinal_status = "NOT_AVAILABLE"
    longitudinal_reason = (
        "Repeatability runs (run_01..run_05) and experimental scenarios (E0..E4) are not chronological "
        "historical time blocks; additionally weights, historical_window_m, and decay_parameter_beta are "
        "PENDING_LECTURER_APPROVAL."
    )

    if temporal_observations is not None and longitudinal_params_ready:
        src_a = weights_cfg.get("source_weights", {}).get("w_a_sources")
        src_c = weights_cfg.get("source_weights", {}).get("w_c_sources")
        longitudinal_series = compute_longitudinal_series(
            temporal_observations,
            m=int(window_m),
            beta=float(beta_val),
            w_a=float(w_a),
            w_c=float(w_c),
            source_weights_a=src_a,
            source_weights_c=src_c,
        )
        longitudinal_status = "COMPUTED"
        longitudinal_reason = "Valid chronological observations and lecturer-approved configuration supplied."

    return {
        "group_id": group_id,
        "dataset_id": aggregated_group.get("dataset_id"),
        "dataset_checksum_sha256": aggregated_group.get("dataset_checksum_sha256"),
        "formula_version": cfg.get("formula_version", FORMULA_VERSION),
        "config_path": str(config_path),
        "config_sha256": cfg_sha256,
        "config_approval_status": approval_status,
        "wqs_status": "COMPUTED" if weights_ready else "BLOCKED_PENDING_LECTURER_APPROVAL",
        "wqs_blocking_reason": (
            None
            if weights_ready
            else "Dimension weights (w_a, w_c / 4-dim) and CampusFlow accuracy numerator adaptation require explicit lecturer approval."
        ),
        "lwqs_status": longitudinal_status,
        "qsd_status": longitudinal_status,
        "longitudinal_blocking_reason": None if longitudinal_status == "COMPUTED" else longitudinal_reason,
        "scenario_quality_scores": scenario_rows,
        "longitudinal_series": longitudinal_series,
    }
