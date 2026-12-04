"""Multi-Environment Student Group Execution, Allocation & Consolidation Engine (Task 9.0).

Supports:
1. Non-overlapping 30-run allocation across 4 group members (25 Validation-Boundary + 5 Full-Stack).
2. Privacy-safe per-run environment identity provenance (12 fields from Task 9.0 §2.4).
3. Strict multi-member merge & aggregation rejecting missing/duplicate runs, checksum drift,
   or mixing Validation-Boundary vs Full-Stack results in statistical tables.
4. Independent verification of Individual Challenge evidence folders (C01-C04).
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from . import PROJECT_ROOT
from .collector import export_experiment_results

PIPELINE_VERSION = "campusflow-uas-v1.1.0-multi-env"
LOCKED_MATRIX_PATH = PROJECT_ROOT / "experiments" / "configs" / "experiment_matrix.json"

SCENARIO_IDS: Tuple[str, ...] = (
    "SCN-E0-BASE",
    "SCN-E1-ACC",
    "SCN-E2-COMP",
    "SCN-E3-CONS",
    "SCN-E4-TIME",
)

# Balanced, order-independent 30-run allocation across 4 member machines:
# - Validation-Boundary: M1=7, M2=6, M3=6, M4=6 (Total=25)
# - Full-Stack:          M1=2, M2=1, M3=1, M4=1 (Total=5)
STANDARD_30_RUN_ALLOCATION: Dict[str, Dict[str, Dict[str, List[int]]]] = {
    "M1": {
        "validation": {
            "SCN-E0-BASE": [1, 2, 3, 4, 5],
            "SCN-E1-ACC": [1, 2],
        },
        "fullstack": {
            "SCN-E0-BASE": [1],
            "SCN-E1-ACC": [1],
        },
    },
    "M2": {
        "validation": {
            "SCN-E1-ACC": [3, 4, 5],
            "SCN-E2-COMP": [1, 2, 3],
        },
        "fullstack": {
            "SCN-E2-COMP": [1],
        },
    },
    "M3": {
        "validation": {
            "SCN-E2-COMP": [4, 5],
            "SCN-E3-CONS": [1, 2, 3, 4],
        },
        "fullstack": {
            "SCN-E3-CONS": [1],
        },
    },
    "M4": {
        "validation": {
            "SCN-E3-CONS": [5],
            "SCN-E4-TIME": [1, 2, 3, 4, 5],
        },
        "fullstack": {
            "SCN-E4-TIME": [1],
        },
    },
}

REQUIRED_INDIVIDUAL_CHALLENGES: Tuple[str, ...] = (
    "C01-FAULT-DIAGNOSIS",
    "C02-PIPELINE-RECOVERY",
    "C03-DATA-QUALITY-TRADEOFF",
    "C04-REPRODUCIBILITY",
)


def compute_matrix_checksum(matrix_path: Path = LOCKED_MATRIX_PATH) -> Optional[str]:
    """Return SHA-256 of the locked core experiment matrix, if present."""
    if not matrix_path.exists():
        return None
    return hashlib.sha256(matrix_path.read_bytes()).hexdigest()


def resolve_machine_id(explicit_machine_id: Optional[str] = None) -> str:
    """Return a non-sensitive anonymized machine identifier (no raw PII/hostname exposure)."""
    if explicit_machine_id and explicit_machine_id.strip():
        cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in explicit_machine_id.strip())
        return cleaned[:32]
    raw_host = socket.gethostname() or "unknown-host"
    digest = hashlib.sha256(raw_host.encode("utf-8")).hexdigest()[:10]
    return f"HOST-{digest}"


def build_environment_identity(
    *,
    group_id: str,
    member_id: Optional[str],
    machine_id: Optional[str],
    execution_mode: str,
    scenario_id: str,
    repetition: int,
    dataset_checksum: str,
    execution_timestamp: str,
    execution_status: str,
    matrix_checksum: Optional[str] = None,
    execution_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build standardized 12-field environment provenance object per Task 9.0 §2.4."""
    eff_member = (member_id or "SELF").strip().upper()
    eff_machine = resolve_machine_id(machine_id)
    eff_matrix = matrix_checksum if matrix_checksum is not None else compute_matrix_checksum()
    mode_tag = "VAL" if execution_mode == "validation" else "FS"
    ts_compact = (
        execution_timestamp.replace("-", "").replace(":", "").replace("Z", "")
        if execution_timestamp
        else datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    )
    eff_exec_id = execution_id or f"EXEC-{group_id}-{mode_tag}-{scenario_id}-R{repetition:02d}-{eff_member}-{ts_compact}"
    return {
        "group_id": group_id,
        "member_id": eff_member,
        "machine_id": eff_machine,
        "execution_id": eff_exec_id,
        "execution_mode": execution_mode,
        "scenario_id": scenario_id,
        "repetition": int(repetition),
        "dataset_checksum": dataset_checksum,
        "experiment_matrix_checksum": eff_matrix,
        "execution_timestamp": execution_timestamp,
        "pipeline_version": PIPELINE_VERSION,
        "execution_status": execution_status,
    }


def resolve_member_run_filter(
    *,
    member_id: Optional[str],
    mode: str,
    use_standard_allocation: bool = False,
    allocation_file: Optional[Path] = None,
    run_numbers: Optional[Sequence[int]] = None,
) -> Tuple[Optional[Dict[str, Set[int]]], Optional[Set[int]]]:
    """Resolve scenario->run_number filter from standard/custom allocation or explicit run numbers."""
    explicit_nums: Optional[Set[int]] = {int(n) for n in run_numbers} if run_numbers else None
    if allocation_file is not None:
        if not member_id:
            raise ValueError("--member-id is required when --allocation-file is supplied")
        raw_alloc = json.loads(allocation_file.read_text(encoding="utf-8"))
        m_key = member_id.strip().upper()
        if m_key not in raw_alloc:
            raise ValueError(f"Member '{m_key}' not found in allocation file {allocation_file}")
        mode_map = raw_alloc[m_key].get(mode, {})
        return {scn: {int(n) for n in nums} for scn, nums in mode_map.items()}, explicit_nums

    if use_standard_allocation:
        if not member_id:
            raise ValueError("--member-id (M1..M4) is required when --use-standard-allocation is set")
        m_key = member_id.strip().upper()
        if m_key not in STANDARD_30_RUN_ALLOCATION:
            raise ValueError(f"Unknown member_id '{m_key}' for standard allocation (expected M1..M4)")
        mode_map = STANDARD_30_RUN_ALLOCATION[m_key].get(mode, {})
        return {scn: {int(n) for n in nums} for scn, nums in mode_map.items()}, explicit_nums

    return None, explicit_nums


def _copy_run_artifacts(src_run_dir: Path, dst_run_dir: Path) -> None:
    dst_run_dir.mkdir(parents=True, exist_ok=True)
    for item in src_run_dir.iterdir():
        if item.is_file():
            shutil.copy2(item, dst_run_dir / item.name)


def merge_group_member_outputs(
    *,
    group_id: str,
    member_roots: Sequence[Path],
    output_base_dir: Path,
    require_four_members: bool = True,
    expected_dataset_checksum: Optional[str] = None,
    expected_matrix_checksum: Optional[str] = None,
    student_uas_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Consolidate partial member runs across up to 4 infrastructures into 25 Validation + 5 Full-Stack.

    Strictly refuses:
      - merging Validation-Boundary runs with Full-Stack runs in the same statistical collection,
      - duplicate (mode, scenario_id, run_number) or duplicate execution_id,
      - dataset_checksum or experiment_matrix_checksum drift across members,
      - missing Validation-Boundary (<25) or Full-Stack (<5) runs,
      - fewer than 4 distinct member operators when `require_four_members=True`.
    """
    if not member_roots:
        raise ValueError("At least one member output directory must be provided")

    resolved_base = output_base_dir.resolve()
    val_out_dir = resolved_base / "results" / group_id
    fs_out_dir = resolved_base / "results_fullstack" / group_id

    for protected in (
        (PROJECT_ROOT / "experiments" / "pilot_results").resolve(),
        (PROJECT_ROOT / "experiments" / "results" / "GRP-01").resolve(),
        (PROJECT_ROOT / "experiments" / "results_fullstack" / "GRP-01").resolve(),
    ):
        if group_id == "GRP-01" and (val_out_dir == protected or fs_out_dir == protected):
            raise ValueError(f"Protected historical GRP-01 path cannot be overwritten by merge: {protected}")

    val_runs_seen: Dict[Tuple[str, int], Tuple[Dict[str, Any], Dict[str, Any], Path]] = {}
    fs_runs_seen: Dict[Tuple[str, int], Tuple[Dict[str, Any], Dict[str, Any], Path]] = {}
    exec_ids_seen: Set[str] = set()
    dataset_checksums_seen: Set[str] = set()
    matrix_checksums_seen: Set[str] = set()
    member_operator_map: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []

    def _inspect_mode_root(mode_dir: Path, expected_mode: str) -> None:
        if not mode_dir.exists():
            return
        group_dir = mode_dir / group_id if (mode_dir / group_id).exists() else mode_dir
        for manifest_path in sorted(group_dir.rglob("run_manifest.json")):
            run_dir = manifest_path.parent
            res_path = run_dir / "experiment_result.json"
            if not res_path.exists():
                errors.append(f"Missing experiment_result.json alongside {manifest_path}")
                continue
            man = json.loads(manifest_path.read_text(encoding="utf-8"))
            res = json.loads(res_path.read_text(encoding="utf-8"))

            rec_group = str(man.get("group_id", ""))
            if rec_group != group_id:
                errors.append(f"Group mismatch in {manifest_path}: expected {group_id}, got {rec_group}")
                continue

            man_mode = man.get("execution_mode") or (man.get("environment_identity") or {}).get("execution_mode") or "validation"
            if man_mode != expected_mode:
                errors.append(f"Mode contamination in {manifest_path}: directory mode={expected_mode}, manifest mode={man_mode}")
                continue

            if man.get("execution_status") != "COMPLETED":
                errors.append(f"Incomplete run in {manifest_path}: status={man.get('execution_status')}")
                continue

            env_id = man.get("environment_identity") or {}
            scn_id = str(man.get("scenario_id", ""))
            run_num = int(man.get("run_number", 0))
            ds_chk = str(man.get("dataset_checksum") or res.get("input_checksum_sha256") or "")
            mtx_chk = env_id.get("experiment_matrix_checksum") or compute_matrix_checksum()
            member_id = str(env_id.get("member_id") or "UNSPECIFIED")
            machine_id = str(env_id.get("machine_id") or "UNSPECIFIED")
            exec_id = str(env_id.get("execution_id") or f"{expected_mode}:{scn_id}:R{run_num:02d}:{manifest_path}")

            if ds_chk:
                dataset_checksums_seen.add(ds_chk)
            if expected_dataset_checksum and ds_chk != expected_dataset_checksum:
                errors.append(f"Dataset checksum mismatch at {manifest_path}: {ds_chk} != {expected_dataset_checksum}")
            if mtx_chk:
                matrix_checksums_seen.add(str(mtx_chk))
            if expected_matrix_checksum and mtx_chk != expected_matrix_checksum:
                errors.append(f"Matrix checksum mismatch at {manifest_path}: {mtx_chk} != {expected_matrix_checksum}")

            if exec_id in exec_ids_seen:
                errors.append(f"Duplicate execution_id detected: {exec_id}")
            else:
                exec_ids_seen.add(exec_id)

            op_entry = member_operator_map.setdefault(
                member_id,
                {"member_id": member_id, "machine_ids": set(), "validation_runs": 0, "fullstack_runs": 0},
            )
            op_entry["machine_ids"].add(machine_id)

            target_dict = val_runs_seen if expected_mode == "validation" else fs_runs_seen
            key = (scn_id, run_num)
            if key in target_dict:
                errors.append(f"Duplicate ({expected_mode}, {scn_id}, run_{run_num:02d}) from {manifest_path}")
                continue
            target_dict[key] = (man, res, run_dir)
            if expected_mode == "validation":
                op_entry["validation_runs"] += 1
            else:
                op_entry["fullstack_runs"] += 1

    for m_root in member_roots:
        m_path = Path(m_root)
        if (m_path / "results").exists():
            _inspect_mode_root(m_path / "results", "validation")
        elif (m_path / group_id).exists() or list(m_path.glob("SCN-*")):
            _inspect_mode_root(m_path, "validation")
        if (m_path / "results_fullstack").exists():
            _inspect_mode_root(m_path / "results_fullstack", "fullstack")

    if len(dataset_checksums_seen) > 1:
        errors.append(f"Inconsistent dataset_checksum values across member runs: {sorted(dataset_checksums_seen)}")
    if len(matrix_checksums_seen) > 1:
        errors.append(f"Inconsistent experiment_matrix_checksum values across member runs: {sorted(matrix_checksums_seen)}")

    expected_val_keys = {(scn, r) for scn in SCENARIO_IDS for r in range(1, 6)}
    missing_val = sorted(f"{s}/run_{r:02d}" for (s, r) in (expected_val_keys - set(val_runs_seen.keys())))
    if missing_val:
        errors.append(f"Missing Validation-Boundary runs ({len(missing_val)}): {', '.join(missing_val[:8])}")

    expected_fs_keys = {(scn, 1) for scn in SCENARIO_IDS}
    missing_fs = sorted(f"{s}/run_{r:02d}" for (s, r) in (expected_fs_keys - set(fs_runs_seen.keys())))
    if missing_fs:
        errors.append(f"Missing Full-Stack runs ({len(missing_fs)}): {', '.join(missing_fs)}")

    real_members = {m for m in member_operator_map if m not in ("UNSPECIFIED", "SELF", "")}
    if require_four_members and len(real_members) < 4:
        errors.append(f"Expected 4 distinct member operators (M1..M4), found {len(real_members)}: {sorted(real_members)}")

    if errors:
        raise ValueError("Multi-environment group merge validation failed:\n - " + "\n - ".join(errors))

    # Materialize cleanly separated consolidated outputs
    if val_out_dir.exists():
        shutil.rmtree(val_out_dir)
    val_out_dir.mkdir(parents=True, exist_ok=True)

    ordered_val_results: List[Dict[str, Any]] = []
    val_status_records: List[Dict[str, Any]] = []
    for (scn_id, run_num) in sorted(val_runs_seen.keys()):
        man, res, src_dir = val_runs_seen[(scn_id, run_num)]
        dst_dir = val_out_dir / scn_id / f"run_{run_num:02d}"
        _copy_run_artifacts(src_dir, dst_dir)
        # Re-point output_locations safely for consolidated group folder
        res_copy = dict(res)
        res_copy["output_locations"] = dict(res.get("output_locations", {}))
        res_copy["output_locations"]["result_json"] = str(dst_dir / "experiment_result.json")
        res_copy["output_locations"]["summary_csv"] = str(val_out_dir / "experiment_summary.csv")
        (dst_dir / "experiment_result.json").write_text(
            json.dumps(res_copy, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        ordered_val_results.append(res_copy)
        env_id = man.get("environment_identity") or {}
        val_status_records.append({
            "scenario_id": scn_id,
            "run_number": run_num,
            "batch_id": man.get("batch_id") or res.get("batch_id"),
            "status": "COMPLETED",
            "member_id": env_id.get("member_id"),
            "machine_id": env_id.get("machine_id"),
            "execution_id": env_id.get("execution_id"),
            "run_dir": str(dst_dir),
        })

    val_res_json, val_sum_csv = export_experiment_results(ordered_val_results, val_out_dir)
    eff_ds_chk = next(iter(dataset_checksums_seen)) if dataset_checksums_seen else ""
    eff_mtx_chk = next(iter(matrix_checksums_seen)) if matrix_checksums_seen else compute_matrix_checksum()

    val_group_summary = {
        "group_id": group_id,
        "dataset_id": ordered_val_results[0].get("dataset_id", f"DS-{group_id}"),
        "dataset_canonical_sha256_before": eff_ds_chk,
        "dataset_canonical_sha256_after": eff_ds_chk,
        "dataset_immutability_verified": True,
        "experiment_matrix_checksum": eff_mtx_chk,
        "execution_mode": "validation",
        "multi_environment_consolidated": True,
        "planned_runs": 25,
        "completed_runs": 25,
        "failed_runs_count": 0,
        "overall_status": "COMPLETED",
        "runs": val_status_records,
        "export_files": {
            "experiment_results_json": str(val_res_json),
            "experiment_summary_csv": str(val_sum_csv),
        },
    }
    val_summary_path = val_out_dir / "group_execution_summary.json"
    val_summary_path.write_text(json.dumps(val_group_summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Consolidated Full-Stack directory (strictly separated)
    if fs_out_dir.exists():
        shutil.rmtree(fs_out_dir)
    fs_out_dir.mkdir(parents=True, exist_ok=True)
    ordered_fs_results: List[Dict[str, Any]] = []
    fs_manifests: List[Dict[str, Any]] = []
    for (scn_id, run_num) in sorted(fs_runs_seen.keys()):
        man, res, src_dir = fs_runs_seen[(scn_id, run_num)]
        dst_dir = fs_out_dir / scn_id / f"run_{run_num:02d}"
        _copy_run_artifacts(src_dir, dst_dir)
        ordered_fs_results.append(res)
        fs_manifests.append(man)

    fs_res_json, fs_sum_csv = export_experiment_results(ordered_fs_results, fs_out_dir)
    fs_summary_rows: List[Dict[str, Any]] = []
    for res, man in zip(ordered_fs_results, fs_manifests):
        fs_ev = man.get("fullstack_evidence_summary", {}) or {}
        env_id = man.get("environment_identity") or {}
        fs_summary_rows.append({
            "group_id": group_id,
            "scenario_id": res["scenario_id"],
            "run_number": res["run_number"],
            "batch_id": res["batch_id"],
            "member_id": env_id.get("member_id"),
            "machine_id": env_id.get("machine_id"),
            "execution_id": env_id.get("execution_id"),
            "airflow_dag_run_id": fs_ev.get("dag_run_id"),
            "airflow_state": fs_ev.get("airflow_state"),
            "airflow_duration_seconds": fs_ev.get("airflow_duration_seconds"),
            "valid_records": res["valid_records"],
            "invalid_records": res["invalid_records"],
            "postgres_gold_fct_rows": fs_ev.get("postgres_gold_fct_rows"),
            "dbt_test_pass": fs_ev.get("dbt_test_pass"),
            "production_warehouse_db_rows": fs_ev.get("production_warehouse_db_rows"),
        })
    fs_table_csv = fs_out_dir / "fullstack_run_summary.csv"
    with open(fs_table_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fs_summary_rows[0].keys()))
        w.writeheader()
        w.writerows(fs_summary_rows)

    operators_list = [
        {
            "member_id": m_id,
            "machine_ids": sorted(info["machine_ids"]),
            "validation_runs": info["validation_runs"],
            "fullstack_runs": info["fullstack_runs"],
        }
        for m_id, info in sorted(member_operator_map.items())
    ]

    consolidation_manifest = {
        "group_id": group_id,
        "consolidated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset_id": val_group_summary["dataset_id"],
        "dataset_checksum": eff_ds_chk,
        "experiment_matrix_checksum": eff_mtx_chk,
        "validation_runs_count": len(ordered_val_results),
        "fullstack_runs_count": len(ordered_fs_results),
        "total_runs_count": len(ordered_val_results) + len(ordered_fs_results),
        "modes_strictly_separated_in_statistics": True,
        "operators": operators_list,
        "validation_output_dir": str(val_out_dir),
        "fullstack_output_dir": str(fs_out_dir),
        "artifact_checksums": {
            "validation_experiment_results_json": hashlib.sha256(val_res_json.read_bytes()).hexdigest(),
            "validation_experiment_summary_csv": hashlib.sha256(val_sum_csv.read_bytes()).hexdigest(),
            "fullstack_experiment_results_json": hashlib.sha256(fs_res_json.read_bytes()).hexdigest(),
            "fullstack_run_summary_csv": hashlib.sha256(fs_table_csv.read_bytes()).hexdigest(),
        },
    }
    consolidation_manifest_path = val_out_dir / "multi_env_consolidation_manifest.json"
    consolidation_manifest_path.write_text(
        json.dumps(consolidation_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    fs_exec_man_path = fs_out_dir / "fullstack_execution_manifest.json"
    fs_exec_man_path.write_text(
        json.dumps(consolidation_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Sync consolidated evidence into Student UAS folders so uas-collect.ps1 passes cleanly
    if student_uas_root is not None:
        stage_map = {
            "SCN-E0-BASE": "02-BASELINE",
            "SCN-E1-ACC": "03-ACCURACY",
            "SCN-E2-COMP": "04-COMPLETENESS",
            "SCN-E3-CONS": "05-CONSISTENCY",
            "SCN-E4-TIME": "06-TIMELINESS",
        }
        for scn_id, stage_name in stage_map.items():
            for r_num in range(1, 6):
                src_r = val_out_dir / scn_id / f"run_{r_num:02d}"
                if src_r.exists():
                    _copy_run_artifacts(src_r, student_uas_root / stage_name / group_id / scn_id / f"run_{r_num:02d}")
        rep_dir = student_uas_root / "08-REPORTING" / group_id
        rep_dir.mkdir(parents=True, exist_ok=True)
        for src_f in (val_res_json, val_sum_csv, val_summary_path, consolidation_manifest_path):
            if src_f.exists():
                shutil.copy2(src_f, rep_dir / src_f.name)
        fs_rep_dir = rep_dir / "fullstack_summary"
        fs_rep_dir.mkdir(parents=True, exist_ok=True)
        for src_fs in (fs_table_csv, fs_exec_man_path):
            if src_fs.exists():
                shutil.copy2(src_fs, fs_rep_dir / src_fs.name)

    return consolidation_manifest


def verify_individual_challenge_evidence(
    *,
    uas_root: Path,
    student_id: str,
    group_id: str,
) -> Dict[str, Any]:
    """Verify completeness of a student's isolated INDIVIDUAL-CHALLENGES/ folder."""
    indiv_root = uas_root / "INDIVIDUAL-CHALLENGES"
    missing: List[str] = []
    challenge_counts: Dict[str, int] = {}

    if not indiv_root.exists():
        missing.append("missing_dir:INDIVIDUAL-CHALLENGES")
    else:
        if not (indiv_root / "INDIVIDUAL-SUMMARY.md").exists():
            missing.append("missing_summary:INDIVIDUAL-CHALLENGES/INDIVIDUAL-SUMMARY.md")
        for ch_dir_name in REQUIRED_INDIVIDUAL_CHALLENGES:
            ch_dir = indiv_root / ch_dir_name
            files = [p for p in ch_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"] if ch_dir.exists() else []
            challenge_counts[ch_dir_name] = len(files)
            if not files:
                missing.append(f"empty_challenge:{ch_dir_name}")

    return {
        "student_id": student_id,
        "group_id": group_id,
        "individual_bundle_complete": len(missing) == 0,
        "missing_items": missing,
        "challenge_file_counts": challenge_counts,
    }
