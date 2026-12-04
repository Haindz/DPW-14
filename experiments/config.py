"""Experiment Configuration Loader & Matrix Builder for CampusFlow UAS.

Isolates the Core Experiment Matrix (5 conditions x 5 repetitions = 25 runs per
group; 175 runs across 7 groups) from extended combined/student variation
scenarios, while preserving all scenarios under explicit activation flags.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from . import resolve_dataset_paths
from .fault_injector import DEFAULT_FAULT_PROFILES, FaultProfile

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "configs" / "experiment_matrix.json"


def derive_deterministic_seed(group_id: str, scenario_id: str, run_number: int, base_seed: int = 2026) -> int:
    """Derive a reproducible integer seed from group_id, scenario_id, and run_number."""
    token = f"{base_seed}:{group_id}:{scenario_id}:{run_number}".encode("utf-8")
    digest = hashlib.sha256(token).hexdigest()[:8]
    return int(digest, 16)


@dataclass
class ExperimentRunConfig:
    """Concrete configuration for a single experimental execution run."""

    experiment_id: str
    group_id: str
    scenario_id: str
    scenario_type: Literal[
        "baseline",
        "instructor_standard",
        "instructor_combined",
        "student_variation",
    ]
    dataset_id: str
    dataset_source: str
    dataset_sources: List[str]
    run_number: int
    repetitions: int
    seed: int
    target_volume: int
    fault_profile: FaultProfile
    channels: List[str]
    batch_id: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "group_id": self.group_id,
            "scenario_id": self.scenario_id,
            "scenario_type": self.scenario_type,
            "dataset_id": self.dataset_id,
            "dataset_source": self.dataset_source,
            "dataset_sources": self.dataset_sources,
            "run_number": self.run_number,
            "repetitions": self.repetitions,
            "seed": self.seed,
            "target_volume": self.target_volume,
            "fault_profile": asdict(self.fault_profile),
            "channels": self.channels,
            "batch_id": self.batch_id,
        }


def load_experiment_matrix(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load the experiment matrix JSON specification."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_run_configs_for_group(
    group_id: str,
    config_path: Optional[Path] = None,
    include_combined: bool = False,
    include_student_variations: bool = False,
) -> List[ExperimentRunConfig]:
    """Expand scenarios into 5-repetition ExperimentRunConfig instances for a group.

    By default returns strictly the Core Matrix (E0 Baseline + E1..E4 = 25 runs).
    Set `include_combined=True` and/or `include_student_variations=True` to
    explicitly enable extended scenarios.
    """
    matrix = load_experiment_matrix(config_path)
    base_seed = int(matrix.get("base_seed", 2026))
    default_reps = int(matrix.get("default_repetitions", 5))

    scenarios: List[Dict[str, Any]] = []
    scenarios.extend(matrix.get("baseline", []))
    scenarios.extend(matrix.get("instructor_standard", []))
    if include_combined:
        scenarios.extend(matrix.get("instructor_combined", []))
    if include_student_variations:
        scenarios.extend(matrix.get("student_variations", []))

    runs: List[ExperimentRunConfig] = []
    for scn in scenarios:
        scn_id = scn["scenario_id"]
        reps = int(scn.get("repetitions", default_reps))
        profile_id = scn["fault_profile_id"]
        base_profile = DEFAULT_FAULT_PROFILES[profile_id]
        override_rate = scn.get("fault_rate_override")
        profile = FaultProfile(
            profile_id=base_profile.profile_id,
            description=base_profile.description,
            fault_rate=float(override_rate) if override_rate is not None else base_profile.fault_rate,
            dimension_weights=dict(scn.get("dimension_weights_override", base_profile.dimension_weights)),
            e1_types=list(scn.get("e1_types_override", base_profile.e1_types)),
            e2_types=list(scn.get("e2_types_override", base_profile.e2_types)),
            e3_types=list(scn.get("e3_types_override", base_profile.e3_types)),
            e4_types=list(scn.get("e4_types_override", base_profile.e4_types)),
            staleness_hours=int(scn.get("staleness_hours", base_profile.staleness_hours)),
            future_skew_hours=int(scn.get("future_skew_hours", base_profile.future_skew_hours)),
            max_staleness_seconds=int(scn.get("max_staleness_seconds", base_profile.max_staleness_seconds)),
            batch_reference_time=str(scn.get("batch_reference_time", base_profile.batch_reference_time)),
        )
        dataset_id = scn.get("dataset_id", "seed_csv_l1")
        resolved_paths = [str(p) for p in resolve_dataset_paths(dataset_id)]
        dataset_source = " + ".join(resolved_paths)

        for run_num in range(1, reps + 1):
            exp_id = f"{group_id}-{scn_id}"
            seed = derive_deterministic_seed(group_id, scn_id, run_num, base_seed=base_seed)
            batch_id = f"BATCH-{exp_id}-R{run_num:02d}"
            runs.append(
                ExperimentRunConfig(
                    experiment_id=exp_id,
                    group_id=group_id,
                    scenario_id=scn_id,
                    scenario_type=scn["scenario_type"],
                    dataset_id=dataset_id,
                    dataset_source=dataset_source,
                    dataset_sources=resolved_paths,
                    run_number=run_num,
                    repetitions=reps,
                    seed=seed,
                    target_volume=int(scn.get("target_volume", 500)),
                    fault_profile=profile,
                    channels=list(scn.get("channels", ["CSV_BATCH"])),
                    batch_id=batch_id,
                )
            )
    return runs
