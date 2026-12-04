"""Regression and Readiness Test Suite for CampusFlow UAS Experiment Support Package.

Covers all 12 mandatory regression tests from Task 8.1.1 plus conservation
invariant failure checks and end-to-end collector verification.
"""

from datetime import datetime, timezone
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments import (
    EXISTING_DATASETS,
    compute_canonical_sha256,
    load_dataset_records,
    resolve_dataset_paths,
)
from experiments.collector import (
    collect_validation_experiment_result,
    compare_against_ground_truth,
    export_experiment_results,
)
from experiments.config import build_run_configs_for_group, derive_deterministic_seed
from experiments.fault_injector import DEFAULT_FAULT_PROFILES, FaultProfile, inject_faults
from experiments.ground_truth import (
    CANONICAL_FIELDS,
    evaluate_record_against_rules,
    generate_baseline_ground_truth,
)
from plugins.validation.contract import CanteenTransactionContract
from plugins.validation.validator import BatchValidator


# 1. Baseline without fault does not produce artificial Precision/Recall/F1
def test_baseline_no_artificial_precision_recall_f1(tmp_path):
    base = load_dataset_records("seed_csv_l1")
    core_runs = build_run_configs_for_group("GRP-01")
    base_cfg = [r for r in core_runs if r.scenario_id == "SCN-E0-BASE" and r.run_number == 1][0]

    inj, manifest = inject_faults(
        base, profile=base_cfg.fault_profile, seed=base_cfg.seed,
        experiment_id=base_cfg.experiment_id, dataset_id=base_cfg.dataset_id,
    )
    res = collect_validation_experiment_result(base_cfg, inj, manifest, artifacts_dir=tmp_path)
    rec_eval = res["ground_truth_comparison"]["record_level_evaluation"]
    metrics = rec_eval["metrics"]

    assert rec_eval["confusion_matrix"] == {
        "true_positives": 0, "false_positives": 0, "true_negatives": 500, "false_negatives": 0
    }
    assert metrics["precision"] is None
    assert metrics["recall"] is None
    assert metrics["f1_score"] is None
    assert metrics["detection_rate"] is None
    assert metrics["accuracy"] == 1.0
    assert metrics["specificity_tnr"] == 1.0
    assert metrics["false_positive_rate"] == 0.0
    assert metrics["quarantine_rate_percent"] == 0.0
    assert rec_eval["conservation_valid"] is True


# 2. E2 omission calculated via dataset-level reconciliation (not record-level FN)
def test_e2_omission_dataset_level_reconciliation():
    base = load_dataset_records("seed_csv_l1")[:100]
    profile = FaultProfile(
        profile_id="E2_OMIT_ONLY",
        description="Only record omission",
        fault_rate=0.20,
        dimension_weights={"E1": 0.0, "E2": 1.0, "E3": 0.0, "E4": 0.0},
        e2_types=["E2_RECORD_OMISSION"],
    )
    core_cfg = [r for r in build_run_configs_for_group("GRP-01") if r.scenario_id == "SCN-E2-COMP"][0]
    inj, manifest = inject_faults(base, profile=profile, seed=101, experiment_id="EXP-E2-OMIT")
    res = collect_validation_experiment_result(core_cfg, inj, manifest)

    rec_eval = res["ground_truth_comparison"]["record_level_evaluation"]
    cm = rec_eval["confusion_matrix"]
    ds_recon = res["dataset_level_reconciliation"]

    assert len(inj) == 80
    assert cm["true_positives"] + cm["false_positives"] + cm["true_negatives"] + cm["false_negatives"] == 80
    assert cm["false_negatives"] == 0  # omitted rows NOT counted as record-level FN
    assert rec_eval["conservation_valid"] is True

    assert ds_recon["expected_count"] == 100
    assert ds_recon["observed_count"] == 80
    assert ds_recon["omission_count"] == 20
    assert ds_recon["completeness_rate"] == 0.8000
    assert len(ds_recon["omitted_transaction_ids"]) == 20


# 3. E1 semantic price error passes arithmetic check but fails catalog check
def test_e1_semantic_price_error_passes_arithmetic_fails_catalog():
    base = load_dataset_records("seed_csv_l1")[:40]
    profile = FaultProfile(
        profile_id="E1_SEM_PRICE",
        description="Semantic menu price fault only",
        fault_rate=0.25,
        dimension_weights={"E1": 1.0, "E2": 0.0, "E3": 0.0, "E4": 0.0},
        e1_types=["E1_SEMANTIC_PRICE_MISMATCH"],
    )
    inj, manifest = inject_faults(base, profile=profile, seed=77, experiment_id="EXP-E1-SEM")

    semantic_entries = [e for e in manifest["records"] if e["fault_type"] == "E1_SEMANTIC_PRICE_MISMATCH"]
    assert len(semantic_entries) == 10

    for entry in semantic_entries:
        rec = inj[entry["record_index"] - 1]
        # Passes arithmetic & Pydantic CanteenTransactionContract
        assert abs(rec["total_amount"] - round(rec["quantity"] * rec["unit_price"], 2)) <= 0.01
        CanteenTransactionContract(**rec)
        # Fails independent catalog check
        eval_res = evaluate_record_against_rules(rec)
        assert eval_res["business_valid"] is False
        assert any(v["code"] == "E1_SEMANTIC_PRICE_MISMATCH" for v in eval_res["violations"])


# 4. E2 missing field and missing value are distinguished
def test_e2_missing_field_vs_missing_value_distinguished():
    base = load_dataset_records("seed_csv_l1")[:60]
    profile = FaultProfile(
        profile_id="E2_SPLIT",
        description="Missing field vs value",
        fault_rate=0.50,
        dimension_weights={"E1": 0.0, "E2": 1.0, "E3": 0.0, "E4": 0.0},
        e2_types=["E2_MISSING_FIELD", "E2_MISSING_VALUE"],
    )
    inj, manifest = inject_faults(base, profile=profile, seed=202, experiment_id="EXP-E2-SPLIT")
    missing_field_entries = [e for e in manifest["records"] if e["fault_type"] == "E2_MISSING_FIELD"]
    missing_val_entries = [e for e in manifest["records"] if e["fault_type"] == "E2_MISSING_VALUE"]

    assert len(missing_field_entries) > 0
    assert len(missing_val_entries) > 0

    for entry in missing_field_entries:
        rec = inj[entry["record_index"] - 1]
        assert len(rec.keys()) == 14  # one key physically deleted
        eval_res = evaluate_record_against_rules(rec)
        assert any(v["code"] == "E2_MISSING_FIELD" for v in eval_res["violations"])

    for entry in missing_val_entries:
        rec = inj[entry["record_index"] - 1]
        assert len(rec.keys()) == 15  # all 15 keys present, one value None or ""
        eval_res = evaluate_record_against_rules(rec)
        assert any(v["code"] == "E2_MISSING_VALUE" for v in eval_res["violations"])


# 5 & 6. E3 donor does not suffer idx==0 bug and ground truth matches actual mutation
def test_e3_no_idx_zero_bug_and_gt_matches_actual_mutation():
    base = load_dataset_records("seed_csv_l1")[:20]
    profile = DEFAULT_FAULT_PROFILES["E3_CONSISTENCY"]

    idx_zero_dup_tested = 0
    for s in range(150):
        inj, manifest = inject_faults(base, profile=profile, seed=s, experiment_id=f"EXP-E3-{s}")
        seen_ids = set()
        # First pass clean IDs into seen_ids for duplicate evaluation
        for e in manifest["records"]:
            if e["expected_valid"]:
                seen_ids.add(e["transaction_id"])

        for e in manifest["records"]:
            rec = inj[e["record_index"] - 1]
            if e["fault_type"] == "E3_DUPLICATE_CONFLICT":
                if e["record_index"] == 1:
                    idx_zero_dup_tested += 1
                assert rec["transaction_id"] != e["original_transaction_id"]
                assert rec["transaction_id"] in seen_ids  # donor must be a clean record
                assert rec["source_channel"] == "CSV_BATCH"  # NOT corrupted to UNAUTHORIZED_SOURCE
            elif not e["expected_valid"]:
                eval_res = evaluate_record_against_rules(rec)
                assert any(v["code"] == e["fault_type"] for v in eval_res["violations"])

    assert idx_zero_dup_tested > 0


# 7. E4 produces verifiable simulated arrival lag without confusing timezone format
def test_e4_arrival_lag_verifiable():
    base = load_dataset_records("seed_csv_l1")[:50]
    profile = DEFAULT_FAULT_PROFILES["E4_TIMELINESS"]
    inj, manifest = inject_faults(base, profile=profile, seed=12, experiment_id="EXP-E4-TEST")

    ref_dt = datetime.fromisoformat(profile.batch_reference_time.replace("Z", "+00:00"))
    delayed_count = 0
    for entry in manifest["records"]:
        t_meta = entry["timeliness_metadata"]
        assert "event_timestamp" in t_meta
        assert "simulated_arrival_timestamp" in t_meta
        assert "batch_reference_time" in t_meta
        assert "arrival_lag_seconds" in t_meta
        assert t_meta["delay_measurement_mode"] == "simulated_arrival_delay"

        if entry["fault_type"] == "E4_DELAYED_ARRIVAL":
            delayed_count += 1
            assert t_meta["arrival_lag_seconds"] > profile.max_staleness_seconds
            rec = inj[entry["record_index"] - 1]
            arrival_dt = datetime.fromisoformat(t_meta["simulated_arrival_timestamp"].replace("Z", "+00:00"))
            eval_res = evaluate_record_against_rules(
                rec, reference_time=ref_dt, actual_arrival_time=arrival_dt, max_staleness_seconds=profile.max_staleness_seconds
            )
            assert any(v["code"] == "E4_DELAYED_ARRIVAL" for v in eval_res["violations"])

    assert delayed_count > 0


# 8. Unknown menu item detected and distinguished from menu-stall mismatch; all violations saved
def test_unknown_menu_item_and_multi_violation_capture():
    base = load_dataset_records("seed_csv_l1")[:5]
    clean = dict(base[0])

    unknown_item = dict(clean)
    unknown_item["item_name"] = "Menu Tidak Terdaftar"
    unknown_item["total_amount"] = unknown_item["total_amount"] + 5000.0  # secondary arithmetic violation
    res_unknown = evaluate_record_against_rules(unknown_item)
    codes_unknown = [v["code"] for v in res_unknown["violations"]]
    assert res_unknown["business_valid"] is False
    assert "E1_UNKNOWN_MENU_ITEM" in codes_unknown
    assert "E1_ARITHMETIC_TOTAL_MISMATCH" in codes_unknown

    wrong_stall_item = dict(clean)
    # Pick an item belonging to another stall
    wrong_stall_item["canteen_stall_id"] = "STALL-01"
    wrong_stall_item["canteen_stall_name"] = "Kantin Barokah"
    wrong_stall_item["item_name"] = "Soto Ayam Komplit"  # belongs to STALL-02
    res_wrong_stall = evaluate_record_against_rules(wrong_stall_item)
    codes_wrong = [v["code"] for v in res_wrong_stall["violations"]]
    assert res_wrong_stall["business_valid"] is False
    assert "E3_MENU_STALL_MISMATCH" in codes_wrong

    gt_manifest = generate_baseline_ground_truth([unknown_item], dataset_id="multi_viol_test")
    assert len(gt_manifest["records"][0]["violations"]) >= 2


# 9. Dataset 1,000 record resolves cleanly with 1,000 unique IDs
def test_composite_dataset_1000_resolution():
    paths = resolve_dataset_paths("seed_plus_acceptance_1000")
    assert len(paths) == 2
    assert all(p.exists() for p in paths)

    records = load_dataset_records("seed_plus_acceptance_1000")
    assert len(records) == 1000
    assert len({r["transaction_id"] for r in records}) == 1000

    ext_runs = build_run_configs_for_group("GRP-01", include_student_variations=True)
    perf_cfg = [r for r in ext_runs if r.scenario_id == "SCN-VAR-PERF-1K"][0]
    assert len(perf_cfg.dataset_sources) == 2
    assert perf_cfg.target_volume == 1000


# 10 & 11. Checksums, output locations, and seed determinism
def test_reproducibility_checksums_output_locations_and_determinism(tmp_path):
    base = load_dataset_records("seed_csv_l1")[:50]
    core_cfg = [r for r in build_run_configs_for_group("GRP-01") if r.scenario_id == "SCN-E1-ACC" and r.run_number == 1][0]

    inj1, gt1 = inject_faults(base, profile=core_cfg.fault_profile, seed=core_cfg.seed, experiment_id=core_cfg.experiment_id)
    inj2, gt2 = inject_faults(base, profile=core_cfg.fault_profile, seed=core_cfg.seed, experiment_id=core_cfg.experiment_id)

    assert inj1 == inj2
    assert gt1["input_checksum_sha256"] == gt2["input_checksum_sha256"]
    assert gt1["injected_payload_checksum_sha256"] == gt2["injected_payload_checksum_sha256"]
    assert compute_canonical_sha256(inj1) == gt1["injected_payload_checksum_sha256"]

    res = collect_validation_experiment_result(core_cfg, inj1, gt1, artifacts_dir=tmp_path / "artifacts")
    json_path, csv_path = export_experiment_results([res], tmp_path / "exports")

    locs = res["output_locations"]
    for key in (
        "input_dataset",
        "ground_truth_manifest",
        "injected_dataset",
        "valid_output",
        "quarantine_output",
        "result_json",
        "summary_csv",
    ):
        assert locs[key] is not None
    assert json_path.exists()
    assert csv_path.exists()


# 12. Core matrix produces strictly 25 runs per group (175 across 7 groups)
def test_core_matrix_25_runs_and_extended_45_runs():
    all_core = []
    for g_num in range(1, 8):
        gid = f"GRP-0{g_num}"
        core_runs = build_run_configs_for_group(gid)
        assert len(core_runs) == 25
        assert {r.scenario_id for r in core_runs} == {
            "SCN-E0-BASE", "SCN-E1-ACC", "SCN-E2-COMP", "SCN-E3-CONS", "SCN-E4-TIME"
        }
        all_core.extend(core_runs)

        full_runs = build_run_configs_for_group(gid, include_combined=True, include_student_variations=True)
        assert len(full_runs) == 45

    assert len(all_core) == 175


# Additional safety check: conservation invariant catches mismatched counts
def test_conservation_invariant_flags_mismatch():
    base = load_dataset_records("seed_csv_l1")[:10]
    manifest = generate_baseline_ground_truth(base, dataset_id="inv_test")
    # Pass corrupted counts where valid + quarantine != input
    comp = compare_against_ground_truth(base, base[:9], [], manifest)
    assert comp["evaluation_valid"] is False
    assert len(comp["evaluation_errors"]) > 0
