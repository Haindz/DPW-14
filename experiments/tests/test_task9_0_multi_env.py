"""Regression tests for Task 9.0 Multi-Environment Execution, Allocation, Merge, & Individual Challenges."""

import json
from pathlib import Path

import pytest

from experiments.collector import analyze_group_experiment_evidence
from experiments.multi_env import (
    REQUIRED_INDIVIDUAL_CHALLENGES,
    STANDARD_30_RUN_ALLOCATION,
    merge_group_member_outputs,
    verify_individual_challenge_evidence,
)
from experiments.run_experiment import run_experiment_matrix
from experiments.tests.test_task8_4_2_runner import _create_temp_dataset_b


def test_standard_allocation_partition_covers_exact_30_runs():
    val_seen = []
    fs_seen = []
    for member_id in ("M1", "M2", "M3", "M4"):
        alloc = STANDARD_30_RUN_ALLOCATION[member_id]
        for scn, nums in alloc["validation"].items():
            for n in nums:
                val_seen.append((scn, n))
        for scn, nums in alloc["fullstack"].items():
            for n in nums:
                fs_seen.append((scn, n))

    expected_val = {
        (f"SCN-{code}", r)
        for code in ("E0-BASE", "E1-ACC", "E2-COMP", "E3-CONS", "E4-TIME")
        for r in range(1, 6)
    }
    expected_fs = {
        (f"SCN-{code}", 1)
        for code in ("E0-BASE", "E1-ACC", "E2-COMP", "E3-CONS", "E4-TIME")
    }
    assert len(val_seen) == 25 and set(val_seen) == expected_val
    assert len(fs_seen) == 5 and set(fs_seen) == expected_fs


def _synthesize_member_fullstack_runs(
    member_dir: Path,
    group_id: str,
    member_id: str,
    machine_id: str,
    val_source_group_dir: Path,
    fs_alloc: dict,
):
    for scn_id, nums in fs_alloc.items():
        for run_num in nums:
            src_run = val_source_group_dir / scn_id / f"run_{run_num:02d}"
            dst_run = member_dir / "results_fullstack" / group_id / scn_id / f"run_{run_num:02d}"
            dst_run.mkdir(parents=True, exist_ok=True)
            for item in src_run.iterdir():
                if item.is_file():
                    content = item.read_text(encoding="utf-8")
                    dst_run.joinpath(item.name).write_text(content, encoding="utf-8")

            man_path = dst_run / "run_manifest.json"
            res_path = dst_run / "experiment_result.json"
            man = json.loads(man_path.read_text(encoding="utf-8"))
            res = json.loads(res_path.read_text(encoding="utf-8"))

            man["execution_mode"] = "fullstack"
            man["batch_id"] = f"FS-{man['batch_id']}"
            man["environment_identity"]["execution_mode"] = "fullstack"
            man["environment_identity"]["member_id"] = member_id
            man["environment_identity"]["machine_id"] = machine_id
            man["environment_identity"]["execution_id"] = (
                f"EXEC-{group_id}-FS-{scn_id}-R{run_num:02d}-{member_id}-TEST"
            )
            man["fullstack_evidence_summary"] = {
                "dag_run_id": f"fs_{group_id}_{scn_id}_r{run_num:02d}_{member_id}",
                "airflow_state": "success",
                "airflow_duration_seconds": 140.0 if scn_id != "SCN-E2-COMP" else 13.0,
                "postgres_gold_fct_rows": 462 if scn_id != "SCN-E2-COMP" else 0,
                "dbt_test_pass": 57 if scn_id != "SCN-E2-COMP" else None,
                "production_warehouse_db_rows": 238,
            }
            res["batch_id"] = man["batch_id"]
            res["environment_identity"] = man["environment_identity"]
            man_path.write_text(json.dumps(man, indent=2), encoding="utf-8")
            res_path.write_text(json.dumps(res, indent=2), encoding="utf-8")


def test_multi_member_split_merge_and_negative_guards(tmp_path):
    ds_path = _create_temp_dataset_b(tmp_path, group_date="2026-11-27", seed=202606)
    members_root = tmp_path / "members"
    member_dirs = []

    for idx, m_id in enumerate(("M1", "M2", "M3", "M4"), start=1):
        m_dir = members_root / m_id
        member_dirs.append(m_dir)
        mach_id = f"PC-{m_id}-0{idx}"
        val_summary = run_experiment_matrix(
            group_id="GRP-06",
            dataset_path=ds_path,
            scenario="ALL",
            repetitions=5,
            mode="validation",
            output_root=m_dir / "results",
            generation_seed=202606,
            member_id=m_id,
            machine_id=mach_id,
            use_allocation=True,
        )
        expected_val_cnt = sum(len(v) for v in STANDARD_30_RUN_ALLOCATION[m_id]["validation"].values())
        assert val_summary["completed_runs"] == expected_val_cnt
        assert val_summary["dataset_immutability_verified"] is True

        # Check all 12 environment_identity fields on first run
        first_manifest_path = next((m_dir / "results" / "GRP-06").rglob("run_manifest.json"))
        env_id = json.loads(first_manifest_path.read_text(encoding="utf-8"))["environment_identity"]
        for req_k in (
            "group_id",
            "member_id",
            "machine_id",
            "execution_id",
            "execution_mode",
            "scenario_id",
            "repetition",
            "dataset_checksum",
            "experiment_matrix_checksum",
            "execution_timestamp",
            "pipeline_version",
            "execution_status",
        ):
            assert req_k in env_id and env_id[req_k] not in (None, "")
        assert env_id["member_id"] == m_id
        assert env_id["machine_id"] == mach_id

        _synthesize_member_fullstack_runs(
            member_dir=m_dir,
            group_id="GRP-06",
            member_id=m_id,
            machine_id=mach_id,
            val_source_group_dir=m_dir / "results" / "GRP-06",
            fs_alloc=STANDARD_30_RUN_ALLOCATION[m_id]["fullstack"],
        )

    # Positive merge across 4 separate member directories (including Student UAS stage sync)
    consolidated_base = tmp_path / "consolidated"
    cons_uas = tmp_path / "cons_uas"
    merged = merge_group_member_outputs(
        group_id="GRP-06",
        member_roots=member_dirs,
        output_base_dir=consolidated_base,
        student_uas_root=cons_uas,
    )
    assert merged["validation_runs_count"] == 25
    assert merged["fullstack_runs_count"] == 5
    assert merged["total_runs_count"] == 30
    assert merged["modes_strictly_separated_in_statistics"] is True
    assert len(merged["operators"]) == 4
    assert (cons_uas / "02-BASELINE" / "GRP-06" / "SCN-E0-BASE" / "run_01" / "run_manifest.json").exists()
    assert (cons_uas / "06-TIMELINESS" / "GRP-06" / "SCN-E4-TIME" / "run_05" / "run_manifest.json").exists()
    assert (cons_uas / "08-REPORTING" / "GRP-06" / "fullstack_summary" / "fullstack_run_summary.csv").exists()

    # Strictly analyze Validation-Boundary only
    qs_out = tmp_path / "qs_out"
    score_man = analyze_group_experiment_evidence(
        group_id="GRP-06",
        results_dir=consolidated_base / "results" / "GRP-06",
        output_dir=qs_out,
    )
    assert score_man["included_runs_count"] == 25
    assert score_man["missing_runs_count"] == 0
    assert score_man["excluded_runs_count"] == 0

    # Negative 1: duplicate run rejected
    dup_dir = tmp_path / "dup_m1"
    dup_dir.mkdir()
    _ = merge_group_member_outputs(group_id="GRP-06", member_roots=member_dirs, output_base_dir=tmp_path / "c2")
    with pytest.raises(ValueError, match="Duplicate"):
        merge_group_member_outputs(
            group_id="GRP-06",
            member_roots=[member_dirs[0], member_dirs[0], member_dirs[1], member_dirs[2], member_dirs[3]],
            output_base_dir=tmp_path / "c_dup",
        )

    # Negative 2: missing run rejected (<4 members / missing E4)
    with pytest.raises(ValueError, match="Missing"):
        merge_group_member_outputs(
            group_id="GRP-06",
            member_roots=member_dirs[:3],
            output_base_dir=tmp_path / "c_missing",
            require_four_members=False,
        )

    # Negative 3: dataset_checksum mismatch rejected
    tampered_man = member_dirs[1] / "results" / "GRP-06" / "SCN-E1-ACC" / "run_03" / "run_manifest.json"
    orig_man_text = tampered_man.read_text(encoding="utf-8")
    obj = json.loads(orig_man_text)
    obj["dataset_checksum"] = "0" * 64
    tampered_man.write_text(json.dumps(obj), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="Inconsistent dataset_checksum"):
            merge_group_member_outputs(
                group_id="GRP-06",
                member_roots=member_dirs,
                output_base_dir=tmp_path / "c_chk",
            )
    finally:
        tampered_man.write_text(orig_man_text, encoding="utf-8")

    # Negative 4: mode contamination rejected
    contam_man = member_dirs[0] / "results" / "GRP-06" / "SCN-E0-BASE" / "run_01" / "run_manifest.json"
    orig_c_text = contam_man.read_text(encoding="utf-8")
    c_obj = json.loads(orig_c_text)
    c_obj["execution_mode"] = "fullstack"
    contam_man.write_text(json.dumps(c_obj), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="Mode contamination"):
            merge_group_member_outputs(
                group_id="GRP-06",
                member_roots=member_dirs,
                output_base_dir=tmp_path / "c_mode",
            )
    finally:
        contam_man.write_text(orig_c_text, encoding="utf-8")


def test_individual_challenge_evidence_verification(tmp_path):
    uas_sim = tmp_path / "uas_sim"
    res_empty = verify_individual_challenge_evidence(uas_root=uas_sim, student_id="NIM123", group_id="GRP-06")
    assert res_empty["individual_bundle_complete"] is False

    indiv = uas_sim / "INDIVIDUAL-CHALLENGES"
    indiv.mkdir(parents=True)
    (indiv / "INDIVIDUAL-SUMMARY.md").write_text("# Summary", encoding="utf-8")
    for ch in REQUIRED_INDIVIDUAL_CHALLENGES:
        ch_dir = indiv / ch
        ch_dir.mkdir(parents=True)
        (ch_dir / "evidence.md").write_text("ok", encoding="utf-8")

    res_ok = verify_individual_challenge_evidence(uas_root=uas_sim, student_id="NIM123", group_id="GRP-06")
    assert res_ok["individual_bundle_complete"] is True
    assert res_ok["missing_items"] == []
