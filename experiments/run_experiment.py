#!/usr/bin/env python3
"""CampusFlow Repeated Experiment Engine (Task 8.4.2 — Validation-Boundary Mode).

Executes the core E0-E4 x 5 repetitions (25 runs) sequentially for a single
group using an immutable, verified Group Dataset B while keeping ground truth
strictly isolated from BatchValidator. Supports deterministic E4 reference time,
per-run artifact isolation, dataset checksum verification, and safe --resume.
"""

import argparse
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments import LAYER3_DIR, compute_canonical_sha256
from experiments.collector import (
    collect_validation_experiment_result,
    export_experiment_results,
)
from experiments.config import ExperimentRunConfig, build_run_configs_for_group
from experiments.fault_injector import inject_faults
from experiments.ground_truth import parse_iso_utc

if str(LAYER3_DIR) not in sys.path:
    sys.path.insert(0, str(LAYER3_DIR))

from plugins.validation.validator import BatchValidator  # noqa: E402

SCENARIO_CODE_MAP: Dict[str, str] = {
    "E0": "SCN-E0-BASE",
    "E1": "SCN-E1-ACC",
    "E2": "SCN-E2-COMP",
    "E3": "SCN-E3-CONS",
    "E4": "SCN-E4-TIME",
}

SCENARIO_STUDENT_FOLDER_MAP: Dict[str, str] = {
    "SCN-E0-BASE": "02-BASELINE",
    "SCN-E1-ACC": "03-ACCURACY",
    "SCN-E2-COMP": "04-COMPLETENESS",
    "SCN-E3-CONS": "05-CONSISTENCY",
    "SCN-E4-TIME": "06-TIMELINESS",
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


def _derive_reference_time(
    records: List[Dict[str, Any]], explicit_ref_time: Optional[str] = None
) -> Tuple[str, str]:
    """Resolve an explicit UTC ISO-8601 reference time matching the dataset date."""
    if explicit_ref_time:
        parsed = parse_iso_utc(explicit_ref_time)
        if parsed is None:
            raise ValueError(
                f"Invalid --reference-time '{explicit_ref_time}'. Must match ISO-8601 UTC YYYY-MM-DDTHH:MM:SSZ."
            )
        return parsed.strftime("%Y-%m-%dT%H:%M:%SZ"), "explicit_cli_parameter"

    event_dates = sorted({
        str(r.get("timestamp", ""))[:10]
        for r in records
        if isinstance(r.get("timestamp"), str) and len(str(r.get("timestamp"))) >= 10
    })
    if not event_dates:
        raise ValueError("Cannot derive E4 reference_time: dataset has no valid event timestamps.")
    target_date = event_dates[-1]
    return f"{target_date}T20:00:00Z", f"derived_from_dataset_date({target_date}T20:00:00Z)"


def _discover_dataset_manifest(
    dataset_path: Path, group_id: str, explicit_manifest: Optional[Path]
) -> Optional[Dict[str, Any]]:
    """Locate and load Dataset B manifest if available."""
    candidates: List[Path] = []
    if explicit_manifest is not None:
        candidates.append(explicit_manifest)
    else:
        candidates.append(dataset_path.parent / f"{group_id}_dataset_manifest.json")
        candidates.append(dataset_path.parent / f"{dataset_path.stem}_manifest.json")

    for cand in candidates:
        if cand.exists():
            with open(cand, "r", encoding="utf-8") as f:
                return json.load(f)
    return None


def _verify_dataset_integrity(
    dataset_path: Path, expected_raw_sha256: Optional[str] = None, expected_canon_sha256: Optional[str] = None
) -> Tuple[List[Dict[str, Any]], str, str]:
    """Load dataset and verify SHA-256 immutability."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Group dataset not found: {dataset_path}")

    raw_sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if expected_raw_sha256 and raw_sha256 != expected_raw_sha256:
        raise RuntimeError(
            f"Dataset immutability violation on '{dataset_path}': raw SHA-256 changed "
            f"(expected={expected_raw_sha256}, actual={raw_sha256})."
        )

    loader = BatchValidator(batch_id="DATASET-VERIFY")
    records = loader.load_records(dataset_path)
    if not records:
        raise ValueError(f"Dataset '{dataset_path}' contains 0 records.")

    canon_sha256 = compute_canonical_sha256(records)
    if expected_canon_sha256 and canon_sha256 != expected_canon_sha256:
        raise RuntimeError(
            f"Dataset immutability violation on '{dataset_path}': canonical SHA-256 changed "
            f"(expected={expected_canon_sha256}, actual={canon_sha256})."
        )

    return records, raw_sha256, canon_sha256


def _is_completed_run_valid(
    run_dir: Path,
    expected_dataset_checksum: str,
    expected_fault_seed: int,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Check whether a run directory holds a complete, uncorrupted COMPLETED run."""
    manifest_path = run_dir / "run_manifest.json"
    if not manifest_path.exists():
        return False, None, "run_not_started"

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, None, f"corrupt_run_manifest:{exc}"

    if manifest.get("dataset_checksum") not in (None, expected_dataset_checksum):
        raise RuntimeError(
            f"Resume aborted in {run_dir}: dataset checksum mismatch "
            f"(previous={manifest.get('dataset_checksum')}, current={expected_dataset_checksum})."
        )
    if manifest.get("fault_injection_seed") not in (None, expected_fault_seed):
        raise RuntimeError(
            f"Resume aborted in {run_dir}: fault_injection_seed mismatch "
            f"(previous={manifest.get('fault_injection_seed')}, current={expected_fault_seed})."
        )

    if manifest.get("execution_status") != "COMPLETED":
        return False, None, f"prior_status={manifest.get('execution_status')}"

    if not (manifest.get("conservation_valid") and manifest.get("evaluation_valid")):
        return False, None, "prior_evaluation_invalid"

    for fname in REQUIRED_RUN_ARTIFACTS:
        if not (run_dir / fname).exists():
            return False, None, f"missing_artifact:{fname}"

    try:
        result_obj = json.loads((run_dir / "experiment_result.json").read_text(encoding="utf-8"))
    except Exception as exc:
        return False, None, f"corrupt_experiment_result:{exc}"

    return True, result_obj, "completed_verified"


def _sync_to_student_folders(
    student_uas_root: Path,
    group_id: str,
    run_dirs_by_scenario: Dict[str, List[Path]],
    group_summary_paths: Dict[str, Path],
) -> None:
    """Copy verified group run artifacts cleanly into student stage folders 02..06."""
    for scn_id, run_dirs in run_dirs_by_scenario.items():
        stage_name = SCENARIO_STUDENT_FOLDER_MAP.get(scn_id)
        if not stage_name or not run_dirs:
            continue
        dest_scn_dir = student_uas_root / stage_name / group_id / scn_id
        dest_scn_dir.mkdir(parents=True, exist_ok=True)
        for src_run_dir in run_dirs:
            dest_run_dir = dest_scn_dir / src_run_dir.name
            dest_run_dir.mkdir(parents=True, exist_ok=True)
            for fname in REQUIRED_RUN_ARTIFACTS:
                src_file = src_run_dir / fname
                if src_file.exists():
                    shutil.copy2(src_file, dest_run_dir / fname)

    # Also copy group summary into 08-REPORTING/<group_id>/
    report_dest = student_uas_root / "08-REPORTING" / group_id
    report_dest.mkdir(parents=True, exist_ok=True)
    for label, p in group_summary_paths.items():
        if p.exists():
            shutil.copy2(p, report_dest / p.name)


def run_experiment_matrix(
    group_id: str,
    dataset_path: Path,
    scenario: str = "ALL",
    repetitions: int = 5,
    mode: str = "validation",
    output_root: Path = PROJECT_ROOT / "experiments" / "results",
    manifest_path: Optional[Path] = None,
    dataset_id: Optional[str] = None,
    generation_seed: Optional[int] = None,
    reference_time: Optional[str] = None,
    student_uas_root: Optional[Path] = None,
    resume: bool = False,
    force: bool = False,
    dry_run: bool = False,
    on_before_run_hook: Optional[Callable[[ExperimentRunConfig, Path], None]] = None,
    member_id: Optional[str] = None,
    machine_id: Optional[str] = None,
    run_numbers: Optional[List[int]] = None,
    use_allocation: bool = False,
    allocation_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute up to 25 sequential runs (E0-E4 x 5 reps) with isolation & recovery."""
    resolved_out_root = output_root.resolve()
    pilot_root = (PROJECT_ROOT / "experiments" / "pilot_results").resolve()
    validation_default_root = (PROJECT_ROOT / "experiments" / "results").resolve()
    if resolved_out_root == pilot_root or pilot_root in resolved_out_root.parents:
        raise ValueError(
            f"Forbidden output_root '{resolved_out_root}': cannot write into historical pilot directory '{pilot_root}'."
        )

    if mode == "fullstack":
        target_fs_root = (
            PROJECT_ROOT / "experiments" / "results_fullstack"
            if resolved_out_root == validation_default_root
            else output_root
        )
        from experiments.run_fullstack import run_fullstack_matrix

        return run_fullstack_matrix(
            group_id=group_id,
            dataset_path=dataset_path,
            scenario=scenario,
            repetitions=repetitions,
            output_root=target_fs_root,
            manifest_path=manifest_path,
            dataset_id=dataset_id,
            generation_seed=generation_seed,
            reference_time=reference_time,
            resume=resume,
            force=force,
            dry_run=dry_run,
            member_id=member_id,
            machine_id=machine_id,
            run_numbers=run_numbers,
            use_allocation=use_allocation,
            allocation_file=allocation_file,
        )

    if mode != "validation":
        raise ValueError(f"Unsupported execution mode '{mode}'. Expected 'validation' or 'fullstack'.")

    ds_manifest = _discover_dataset_manifest(dataset_path, group_id, manifest_path)
    exp_raw_sha = ds_manifest.get("raw_file_sha256") if ds_manifest else None
    exp_canon_sha = ds_manifest.get("output_checksum") or ds_manifest.get("canonical_records_sha256") if ds_manifest else None

    baseline_records, raw_sha_before, canon_sha_before = _verify_dataset_integrity(
        dataset_path, expected_raw_sha256=exp_raw_sha, expected_canon_sha256=exp_canon_sha
    )

    eff_dataset_id = dataset_id or (ds_manifest.get("dataset_id") if ds_manifest else f"DS-{group_id}")
    eff_gen_seed = generation_seed if generation_seed is not None else (ds_manifest.get("generation_seed") if ds_manifest else None)
    eff_ref_time, ref_time_basis = _derive_reference_time(baseline_records, explicit_ref_time=reference_time)

    # Load official core matrix from experiments/config.py (never duplicate matrix)
    core_runs = build_run_configs_for_group(group_id)
    if scenario != "ALL":
        target_scn_id = SCENARIO_CODE_MAP[scenario]
        core_runs = [r for r in core_runs if r.scenario_id == target_scn_id]
    core_runs = [r for r in core_runs if r.run_number <= repetitions]

    from experiments.multi_env import build_environment_identity, compute_matrix_checksum, resolve_member_run_filter

    alloc_map, explicit_nums = resolve_member_run_filter(
        member_id=member_id,
        mode="validation",
        use_standard_allocation=use_allocation,
        allocation_file=allocation_file,
        run_numbers=run_numbers,
    )
    if alloc_map is not None:
        core_runs = [r for r in core_runs if r.run_number in alloc_map.get(r.scenario_id, set())]
    if explicit_nums is not None:
        core_runs = [r for r in core_runs if r.run_number in explicit_nums]
    matrix_sha = compute_matrix_checksum()

    # Bind Dataset B identity & E4 reference time explicitly into run configs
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
                fault_profile=updated_profile,
            )
        )

    if dry_run:
        return {
            "dry_run": True,
            "group_id": group_id,
            "dataset_id": eff_dataset_id,
            "dataset_path": str(dataset_path),
            "dataset_raw_sha256": raw_sha_before,
            "dataset_canonical_sha256": canon_sha_before,
            "generation_seed": eff_gen_seed,
            "reference_time": eff_ref_time,
            "reference_time_basis": ref_time_basis,
            "planned_runs_count": len(bound_runs),
            "planned_runs": [r.to_dict() for r in bound_runs],
        }

    group_out_dir = resolved_out_root / group_id
    group_out_dir.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    run_status_records: List[Dict[str, Any]] = []
    run_dirs_by_scn: Dict[str, List[Path]] = {}
    failed_runs: List[str] = []

    for cfg in bound_runs:
        # Verify dataset immutability on disk prior to every single run
        _verify_dataset_integrity(
            dataset_path, expected_raw_sha256=raw_sha_before, expected_canon_sha256=canon_sha_before
        )

        run_dir = group_out_dir / cfg.scenario_id / f"run_{cfg.run_number:02d}"
        run_dir.mkdir(parents=True, exist_ok=True)
        run_dirs_by_scn.setdefault(cfg.scenario_id, []).append(run_dir)

        completed_ok, existing_res, check_reason = _is_completed_run_valid(
            run_dir, expected_dataset_checksum=canon_sha_before, expected_fault_seed=cfg.seed
        )

        if completed_ok and resume:
            results.append(existing_res)
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": "SKIPPED_ALREADY_COMPLETED",
                "run_dir": str(run_dir),
            })
            continue

        if completed_ok and not resume and not force:
            raise RuntimeError(
                f"Run already completed at '{run_dir}'. Pass --resume to continue unfinished runs or --force to re-execute."
            )

        log_lines: List[str] = []
        run_started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        log_lines.append(f"[{run_started_utc}] START {cfg.experiment_id} run={cfg.run_number} batch_id={cfg.batch_id}")
        log_lines.append(f"  dataset_id={eff_dataset_id} canonical_sha256={canon_sha_before} generation_seed={eff_gen_seed}")
        log_lines.append(f"  fault_injection_seed={cfg.seed} reference_time={eff_ref_time} ({ref_time_basis})")
        log_lines.append(f"  resume_check={check_reason}")

        try:
            if on_before_run_hook is not None:
                on_before_run_hook(cfg, run_dir)

            # Work on fresh in-memory copy of verified Dataset B
            working_baseline = deepcopy(baseline_records)

            injected_records, gt_manifest = inject_faults(
                baseline_records=working_baseline,
                profile=cfg.fault_profile,
                seed=cfg.seed,
                experiment_id=cfg.experiment_id,
                dataset_id=eff_dataset_id,
            )
            log_lines.append(
                f"  injected: output_count={len(injected_records)} omitted={gt_manifest['omitted_count']} "
                f"by_type={json.dumps(gt_manifest['injected_by_type'])}"
            )

            # Collector runs BatchValidator cleanly (no fault labels passed to validator)
            validator = BatchValidator(batch_id=cfg.batch_id)
            valid_records, quarantined_records, _ = validator.validate_records(injected_records)

            res = collect_validation_experiment_result(
                run_config=cfg,
                input_records=injected_records,
                manifest=gt_manifest,
                pipeline_logs={
                    "execution_mode": "validation_boundary",
                    "live_fullstack_executed": False,
                    "generation_seed": eff_gen_seed,
                    "reference_time": eff_ref_time,
                    "reference_time_basis": ref_time_basis,
                },
            )

            gt_path = run_dir / "ground_truth_manifest.json"
            inj_path = run_dir / "injected_dataset.json"
            val_path = run_dir / "valid_output.json"
            quar_path = run_dir / "quarantine_output.json"
            res_path = run_dir / "experiment_result.json"
            manifest_out_path = run_dir / "run_manifest.json"
            log_path = run_dir / "execution_log.txt"

            gt_path.write_text(json.dumps(gt_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            inj_path.write_text(json.dumps(injected_records, indent=2, ensure_ascii=False), encoding="utf-8")
            val_path.write_text(json.dumps(valid_records, indent=2, ensure_ascii=False), encoding="utf-8")
            quar_path.write_text(json.dumps(quarantined_records, indent=2, ensure_ascii=False), encoding="utf-8")

            res["output_locations"].update({
                "input_dataset": str(dataset_path),
                "ground_truth_manifest": str(gt_path),
                "injected_dataset": str(inj_path),
                "valid_output": str(val_path),
                "quarantine_output": str(quar_path),
                "result_json": str(res_path),
                "summary_csv": str(group_out_dir / "experiment_summary.csv"),
            })
            res["generation_seed"] = eff_gen_seed
            res["reference_time"] = eff_ref_time
            res["reference_time_basis"] = ref_time_basis

            res_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

            run_ended_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            rec_eval = res["ground_truth_comparison"]["record_level_evaluation"]
            eval_valid = bool(res["execution_status"]["evaluation_valid"])
            cons_valid = bool(rec_eval["conservation_valid"])
            exec_status = "COMPLETED" if (eval_valid and cons_valid) else "FAILED"
            env_identity = build_environment_identity(
                group_id=cfg.group_id,
                member_id=member_id,
                machine_id=machine_id,
                execution_mode="validation",
                scenario_id=cfg.scenario_id,
                repetition=cfg.run_number,
                dataset_checksum=canon_sha_before,
                execution_timestamp=run_started_utc,
                execution_status=exec_status,
                matrix_checksum=matrix_sha,
            )
            res["environment_identity"] = env_identity
            res_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

            run_manifest = {
                "experiment_id": cfg.experiment_id,
                "group_id": cfg.group_id,
                "dataset_id": eff_dataset_id,
                "dataset_checksum": canon_sha_before,
                "dataset_raw_sha256": raw_sha_before,
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "execution_mode": "validation",
                "environment_identity": env_identity,
                "generation_seed": eff_gen_seed,
                "fault_injection_seed": cfg.seed,
                "reference_time": eff_ref_time,
                "reference_time_basis": ref_time_basis,
                "start_time": run_started_utc,
                "end_time": run_ended_utc,
                "execution_status": exec_status,
                "input_record_count": res["input_records"],
                "valid_record_count": res["valid_records"],
                "quarantine_record_count": res["invalid_records"],
                "conservation_valid": cons_valid,
                "evaluation_valid": eval_valid,
                "output_paths": {
                    "run_manifest": str(manifest_out_path),
                    "ground_truth_manifest": str(gt_path),
                    "injected_dataset": str(inj_path),
                    "valid_output": str(val_path),
                    "quarantine_output": str(quar_path),
                    "experiment_result": str(res_path),
                    "execution_log": str(log_path),
                },
            }
            manifest_out_path.write_text(json.dumps(run_manifest, indent=2, ensure_ascii=False), encoding="utf-8")

            log_lines.append(
                f"  metrics: valid={res['valid_records']} quar={res['invalid_records']} "
                f"conservation={cons_valid} evaluation_valid={eval_valid} status={exec_status}"
            )
            log_lines.append(f"[{run_ended_utc}] END {exec_status}")
            log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

            results.append(res)
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": exec_status,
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
                "generation_seed": eff_gen_seed,
                "fault_injection_seed": cfg.seed,
                "reference_time": eff_ref_time,
                "reference_time_basis": ref_time_basis,
                "start_time": run_started_utc,
                "end_time": run_ended_utc,
                "execution_status": "FAILED",
                "error_message": str(exc),
                "input_record_count": 0,
                "valid_record_count": 0,
                "quarantine_record_count": 0,
                "conservation_valid": False,
                "evaluation_valid": False,
                "output_paths": {"execution_log": str(run_dir / "execution_log.txt")},
            }
            (run_dir / "run_manifest.json").write_text(json.dumps(fail_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            failed_runs.append(f"{cfg.scenario_id}/run_{cfg.run_number:02d}")
            run_status_records.append({
                "scenario_id": cfg.scenario_id,
                "run_number": cfg.run_number,
                "batch_id": cfg.batch_id,
                "status": "FAILED",
                "error": str(exc),
                "run_dir": str(run_dir),
            })

    # Post-execution Dataset B immutability verification
    _, raw_sha_after, canon_sha_after = _verify_dataset_integrity(
        dataset_path, expected_raw_sha256=raw_sha_before, expected_canon_sha256=canon_sha_before
    )

    # Export group summary files
    result_json_path, summary_csv_path = export_experiment_results(results, group_out_dir) if results else (
        group_out_dir / "experiment_results.json",
        group_out_dir / "experiment_summary.csv",
    )

    group_summary = {
        "group_id": group_id,
        "dataset_id": eff_dataset_id,
        "dataset_path": str(dataset_path),
        "dataset_raw_sha256_before": raw_sha_before,
        "dataset_raw_sha256_after": raw_sha_after,
        "dataset_canonical_sha256_before": canon_sha_before,
        "dataset_canonical_sha256_after": canon_sha_after,
        "dataset_immutability_verified": (raw_sha_before == raw_sha_after and canon_sha_before == canon_sha_after),
        "generation_seed": eff_gen_seed,
        "reference_time": eff_ref_time,
        "reference_time_basis": ref_time_basis,
        "execution_mode": mode,
        "planned_runs": len(bound_runs),
        "completed_runs": sum(1 for s in run_status_records if s["status"] in ("COMPLETED", "SKIPPED_ALREADY_COMPLETED")),
        "failed_runs_count": len(failed_runs),
        "failed_runs": failed_runs,
        "overall_status": "COMPLETED" if len(failed_runs) == 0 and len(run_status_records) == len(bound_runs) else "PARTIAL_FAILED",
        "runs": run_status_records,
        "export_files": {
            "experiment_results_json": str(result_json_path),
            "experiment_summary_csv": str(summary_csv_path),
        },
    }
    group_summary_path = group_out_dir / "group_execution_summary.json"
    group_summary_path.write_text(json.dumps(group_summary, indent=2, ensure_ascii=False), encoding="utf-8")

    if student_uas_root is not None:
        _sync_to_student_folders(
            student_uas_root=student_uas_root,
            group_id=group_id,
            run_dirs_by_scenario=run_dirs_by_scn,
            group_summary_paths={
                "results": result_json_path,
                "summary": summary_csv_path,
                "group_summary": group_summary_path,
            },
        )

    return group_summary


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CampusFlow UAS Repeated Experiment Runner (E0-E4 x 5 Reps)")
    parser.add_argument("--group-id", required=True, choices=[f"GRP-0{i}" for i in range(1, 8)])
    parser.add_argument("--dataset-path", required=True, type=Path, help="Path to verified Dataset B CSV/JSON")
    parser.add_argument("--manifest-path", default=None, type=Path, help="Optional Dataset B manifest JSON")
    parser.add_argument("--dataset-id", default=None, help="Optional Dataset B ID override")
    parser.add_argument("--generation-seed", default=None, type=int, help="Optional generation seed override")
    parser.add_argument("--scenario", default="ALL", choices=["ALL", "E0", "E1", "E2", "E3", "E4"])
    parser.add_argument("--repetitions", default=5, type=int, choices=[1, 2, 3, 4, 5])
    parser.add_argument("--mode", default="validation", choices=["validation", "fullstack"])
    parser.add_argument("--output-root", default=PROJECT_ROOT / "experiments" / "results", type=Path)
    parser.add_argument("--student-uas-root", default=None, type=Path)
    parser.add_argument("--reference-time", default=None, help="Optional E4 UTC reference timestamp YYYY-MM-DDTHH:MM:SSZ")
    parser.add_argument("--resume", action="store_true", help="Skip already COMPLETED runs and retry FAILED/pending")
    parser.add_argument("--force", action="store_true", help="Allow overwriting prior COMPLETED runs")
    parser.add_argument("--dry-run", action="store_true", help="Validate plan and print runs without executing")
    parser.add_argument("--member-id", default=None, help="Operator member ID (e.g. M1..M4)")
    parser.add_argument("--machine-id", default=None, help="Optional non-sensitive machine alias")
    parser.add_argument("--run-numbers", default=None, help="Comma-separated subset of repetition numbers, e.g. 1,2")
    parser.add_argument("--use-allocation", action="store_true", help="Run only the standard 30-run slice assigned to --member-id")
    parser.add_argument("--allocation-file", default=None, type=Path, help="Optional JSON allocation file")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    parsed_run_nums = (
        [int(tok.strip()) for tok in str(args.run_numbers).split(",") if tok.strip()]
        if args.run_numbers
        else None
    )
    try:
        summary = run_experiment_matrix(
            group_id=args.group_id,
            dataset_path=args.dataset_path,
            scenario=args.scenario,
            repetitions=args.repetitions,
            mode=args.mode,
            output_root=args.output_root,
            manifest_path=args.manifest_path,
            dataset_id=args.dataset_id,
            generation_seed=args.generation_seed,
            reference_time=args.reference_time,
            student_uas_root=args.student_uas_root,
            resume=args.resume,
            force=args.force,
            dry_run=args.dry_run,
            member_id=args.member_id,
            machine_id=args.machine_id,
            run_numbers=parsed_run_nums,
            use_allocation=args.use_allocation,
            allocation_file=args.allocation_file,
        )
    except RuntimeError as exc:
        print(f"[BLOCKED / ERROR] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        if args.mode == "fullstack":
            print(f"[DRY-RUN FULLSTACK] Group={summary['group_id']} Planned={summary['planned_runs_count']} DB={summary['experiment_db']}")
        else:
            print(f"[DRY-RUN] Group={summary['group_id']} Dataset={summary['dataset_id']} RefTime={summary['reference_time']}")
            print(f"          Planned Runs: {summary['planned_runs_count']} (CanonSHA256={summary['dataset_canonical_sha256']})")
        return 0

    print(
        f"[{summary['overall_status']}] Group={summary['group_id']} Completed={summary['completed_runs']}/{summary['planned_runs']} "
        f"Failed={summary['failed_runs_count']} DatasetImmutable={summary['dataset_immutability_verified']}"
    )
    print(f"  Summary CSV  : {summary['export_files']['experiment_summary_csv']}")
    print(f"  Group Summary: {Path(summary['export_files']['experiment_summary_csv']).parent / 'group_execution_summary.json'}")
    return 0 if summary["overall_status"] == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(main())
