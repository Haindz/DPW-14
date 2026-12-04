"""Tests for Task 8.4.2: Deterministic Generator, 25-Run Runner, Isolation & Resume."""

import json
from pathlib import Path
import random
import subprocess
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
LAYER1_DIR = PROJECT_ROOT / "1. Data Source & Ingestion"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(LAYER1_DIR) not in sys.path:
    sys.path.insert(0, str(LAYER1_DIR))

from api.app.generator import generate_transactions
from api.app.models import SourceChannelEnum
from experiments import compute_canonical_sha256
from experiments.ground_truth import CANONICAL_FIELDS
from experiments.run_experiment import REQUIRED_RUN_ARTIFACTS, run_experiment_matrix
from plugins.validation.validator import BatchValidator


# -----------------------------------------------------------------------------
# 8.1 Deterministic Generator Tests
# -----------------------------------------------------------------------------
def test_generator_seed_determinism_and_variation(tmp_path):
    csv_script = LAYER1_DIR / "scripts" / "generate_csv.py"
    f1 = tmp_path / "g1_a.csv"
    f2 = tmp_path / "g1_b.csv"
    f3 = tmp_path / "g2.csv"

    # Corrupt global random state in-process before Python API calls
    random.seed(99999)
    txns_a = generate_transactions(count=500, date_str="2026-11-22", source_channel=SourceChannelEnum.CSV_BATCH, seed=202601)
    random.seed(12345)
    txns_b = generate_transactions(count=500, date_str="2026-11-22", source_channel=SourceChannelEnum.CSV_BATCH, seed=202601)
    txns_c = generate_transactions(count=500, date_str="2026-11-22", source_channel=SourceChannelEnum.CSV_BATCH, seed=202602)

    dumps_a = [t.model_dump(mode="json") for t in txns_a]
    dumps_b = [t.model_dump(mode="json") for t in txns_b]
    dumps_c = [t.model_dump(mode="json") for t in txns_c]

    assert compute_canonical_sha256(dumps_a) == compute_canonical_sha256(dumps_b)
    assert compute_canonical_sha256(dumps_a) != compute_canonical_sha256(dumps_c)
    assert len(dumps_a) == 500
    assert len({d["transaction_id"] for d in dumps_a}) == 500
    assert all(list(d.keys()) == CANONICAL_FIELDS for d in dumps_a)
    assert all(d["timestamp"].startswith("2026-11-22") for d in dumps_a)

    # CLI test: same seed -> byte-identical CSV, different seed -> different CSV, omitted seed -> legacy compatible
    r1 = subprocess.run([sys.executable, str(csv_script), "--records", "500", "--date", "2026-11-22", "--output", str(f1), "--seed", "202601"], capture_output=True, text=True)
    r2 = subprocess.run([sys.executable, str(csv_script), "--records", "500", "--date", "2026-11-22", "--output", str(f2), "--seed", "202601"], capture_output=True, text=True)
    r3 = subprocess.run([sys.executable, str(csv_script), "--records", "500", "--date", "2026-11-22", "--output", str(f3), "--seed", "202602"], capture_output=True, text=True)
    r_legacy = subprocess.run([sys.executable, str(csv_script), "--records", "25", "--date", "2026-11-22", "--output", str(tmp_path / "legacy.csv")], capture_output=True, text=True)

    assert r1.returncode == 0 and r2.returncode == 0 and r3.returncode == 0 and r_legacy.returncode == 0
    assert f1.read_bytes() == f2.read_bytes()
    assert f1.read_bytes() != f3.read_bytes()


# -----------------------------------------------------------------------------
# Helper to prepare an isolated 500-record Dataset B CSV for runner tests
# -----------------------------------------------------------------------------
def _create_temp_dataset_b(tmp_path: Path, group_date: str = "2026-11-22", seed: int = 202601) -> Path:
    csv_script = LAYER1_DIR / "scripts" / "generate_csv.py"
    ds_path = tmp_path / f"GRP-01_DS-GRP-01.csv"
    res = subprocess.run(
        [sys.executable, str(csv_script), "--records", "500", "--date", group_date, "--output", str(ds_path), "--seed", str(seed)],
        capture_output=True, text=True, check=True,
    )
    assert res.returncode == 0
    return ds_path


# -----------------------------------------------------------------------------
# 8.2 Runner Tests (Scenarios, E4 Reference Time, Ground Truth Isolation, Safety)
# -----------------------------------------------------------------------------
def test_runner_single_scenarios_and_e4_reference_time(tmp_path):
    ds_path = _create_temp_dataset_b(tmp_path, group_date="2026-11-22", seed=202601)
    out_root = tmp_path / "results"

    for scn_code in ("E0", "E1", "E2", "E3", "E4"):
        scn_out = tmp_path / f"out_{scn_code}"
        summary = run_experiment_matrix(
            group_id="GRP-01",
            dataset_path=ds_path,
            scenario=scn_code,
            repetitions=5,
            mode="validation",
            output_root=scn_out,
            generation_seed=202601,
        )
        assert summary["planned_runs"] == 5
        assert summary["completed_runs"] == 5
        assert summary["dataset_immutability_verified"] is True
        assert summary["reference_time"] == "2026-11-22T20:00:00Z"

    # Full-stack mode delegates cleanly in dry-run (Task 8.4.4 enabled) and blocks unknown modes
    fs_dry = run_experiment_matrix(
        group_id="GRP-01",
        dataset_path=ds_path,
        scenario="E0",
        repetitions=1,
        mode="fullstack",
        output_root=out_root,
        dry_run=True,
    )
    assert fs_dry["dry_run"] is True
    assert fs_dry["planned_runs_count"] == 1

    with pytest.raises(ValueError, match="Unsupported execution mode"):
        run_experiment_matrix(
            group_id="GRP-01",
            dataset_path=ds_path,
            scenario="E0",
            repetitions=1,
            mode="unknown_mode",
            output_root=out_root,
        )

    # Pilot protection must reject writing into experiments/pilot_results
    with pytest.raises(ValueError, match="pilot directory"):
        run_experiment_matrix(
            group_id="GRP-01",
            dataset_path=ds_path,
            scenario="E0",
            repetitions=1,
            output_root=PROJECT_ROOT / "experiments" / "pilot_results",
        )


# -----------------------------------------------------------------------------
# 8.3 Failure Simulation & Resume Recovery Test
# -----------------------------------------------------------------------------
def test_runner_failure_and_resume_recovery(tmp_path):
    ds_path = _create_temp_dataset_b(tmp_path, group_date="2026-11-22", seed=202601)
    out_root = tmp_path / "resume_results"

    # Fail deliberately on E0 run_03
    def fail_on_run_3(cfg, run_dir):
        if cfg.scenario_id == "SCN-E0-BASE" and cfg.run_number == 3:
            raise RuntimeError("Simulated crash on run 3")

    partial = run_experiment_matrix(
        group_id="GRP-01",
        dataset_path=ds_path,
        scenario="E0",
        repetitions=5,
        output_root=out_root,
        generation_seed=202601,
        on_before_run_hook=fail_on_run_3,
    )
    assert partial["overall_status"] == "PARTIAL_FAILED"
    assert partial["completed_runs"] == 4  # runs 1, 2, 4, 5 succeeded; run 3 failed
    assert partial["failed_runs"] == ["SCN-E0-BASE/run_03"]

    run1_manifest_before = (out_root / "GRP-01" / "SCN-E0-BASE" / "run_01" / "run_manifest.json").read_text(encoding="utf-8")
    run3_manifest = json.loads((out_root / "GRP-01" / "SCN-E0-BASE" / "run_03" / "run_manifest.json").read_text(encoding="utf-8"))
    assert run3_manifest["execution_status"] == "FAILED"

    # Resume without hook: runs 1,2,4,5 must be SKIPPED_ALREADY_COMPLETED; run 3 must COMPLETE
    resumed = run_experiment_matrix(
        group_id="GRP-01",
        dataset_path=ds_path,
        scenario="E0",
        repetitions=5,
        output_root=out_root,
        generation_seed=202601,
        resume=True,
    )
    assert resumed["overall_status"] == "COMPLETED"
    assert resumed["completed_runs"] == 5
    assert resumed["failed_runs_count"] == 0
    assert resumed["dataset_immutability_verified"] is True

    statuses = {r["run_number"]: r["status"] for r in resumed["runs"]}
    assert statuses[1] == "SKIPPED_ALREADY_COMPLETED"
    assert statuses[2] == "SKIPPED_ALREADY_COMPLETED"
    assert statuses[3] == "COMPLETED"
    assert statuses[4] == "SKIPPED_ALREADY_COMPLETED"
    assert statuses[5] == "SKIPPED_ALREADY_COMPLETED"

    # Run 1 manifest was untouched (never overwritten)
    run1_manifest_after = (out_root / "GRP-01" / "SCN-E0-BASE" / "run_01" / "run_manifest.json").read_text(encoding="utf-8")
    assert run1_manifest_before == run1_manifest_after


# -----------------------------------------------------------------------------
# 8.4 Full 25-Run Integration Test (GRP-01 x E0-E4 x 5 repetitions)
# -----------------------------------------------------------------------------
def test_grp01_full_25_run_integration(tmp_path):
    ds_path = _create_temp_dataset_b(tmp_path, group_date="2026-11-22", seed=202601)
    out_root = tmp_path / "full_25_results"

    summary = run_experiment_matrix(
        group_id="GRP-01",
        dataset_path=ds_path,
        scenario="ALL",
        repetitions=5,
        mode="validation",
        output_root=out_root,
        dataset_id="DS-GRP-01",
        generation_seed=202601,
    )

    assert summary["planned_runs"] == 25
    assert summary["completed_runs"] == 25
    assert summary["failed_runs_count"] == 0
    assert summary["overall_status"] == "COMPLETED"
    assert summary["dataset_immutability_verified"] is True
    assert summary["reference_time"] == "2026-11-22T20:00:00Z"

    results_json = json.loads(Path(summary["export_files"]["experiment_results_json"]).read_text(encoding="utf-8"))
    assert len(results_json) == 25

    seen_fault_seeds = set()
    for scn_id in ("SCN-E0-BASE", "SCN-E1-ACC", "SCN-E2-COMP", "SCN-E3-CONS", "SCN-E4-TIME"):
        for r_num in range(1, 6):
            r_dir = out_root / "GRP-01" / scn_id / f"run_{r_num:02d}"
            for fname in REQUIRED_RUN_ARTIFACTS:
                assert (r_dir / fname).exists()
            rm = json.loads((r_dir / "run_manifest.json").read_text(encoding="utf-8"))
            assert rm["execution_status"] == "COMPLETED"
            assert rm["conservation_valid"] is True
            assert rm["evaluation_valid"] is True
            assert rm["generation_seed"] == 202601
            assert rm["fault_injection_seed"] != rm["generation_seed"]
            seen_fault_seeds.add(rm["fault_injection_seed"])

            # Verify ground truth labels were NOT leaked into injected_dataset.json
            inj = json.loads((r_dir / "injected_dataset.json").read_text(encoding="utf-8"))
            for rec in inj:
                assert "fault_type" not in rec
                assert "expected_valid" not in rec
                assert "injection_id" not in rec

    assert len(seen_fault_seeds) == 25
