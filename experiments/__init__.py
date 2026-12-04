"""CampusFlow UAS Experiment Support Package.

Reuses existing CampusFlow datasets, canonical schema, generators, and
BatchValidator without modifying existing source implementations or Docker
infrastructure.
"""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LAYER1_DIR = PROJECT_ROOT / "1. Data Source & Ingestion"
LAYER2_DIR = PROJECT_ROOT / "2. Processing & Storage"
LAYER3_DIR = PROJECT_ROOT / "3. Orchestration & Monitoring"

EXISTING_DATASETS: Dict[str, Path] = {
    "seed_csv_l1": LAYER1_DIR / "data" / "batch" / "canteen_transactions_seed.csv",
    "seed_csv_l3": LAYER3_DIR / "dags" / "data" / "canteen_transactions_seed.csv",
    "acceptance_csv_l1": LAYER1_DIR / "data" / "batch" / "canteen_transactions_acceptance.csv",
    "kafka_batch_50": LAYER1_DIR / "output" / "kafka_batch.json",
    "kafka_batch_100": LAYER1_DIR / "output" / "kafka_batch_100.json",
    "kafka_batch_acceptance": LAYER1_DIR / "output" / "kafka_batch_acceptance.json",
}

COMPOSITE_DATASETS: Dict[str, List[str]] = {
    "seed_plus_acceptance_1000": ["seed_csv_l1", "acceptance_csv_l1"],
}


def compute_canonical_sha256(payload: Any) -> str:
    """Compute deterministic SHA-256 hex digest using canonical JSON serialization.

    Uses sorted dictionary keys, compact separators (',', ':'), and UTF-8
    encoding so hashes remain invariant across platforms and whitespace formatting.
    """
    serialized = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def resolve_dataset_paths(dataset_id: str) -> List[Path]:
    """Resolve a dataset_id (single or composite) to existing filesystem paths."""
    if dataset_id in COMPOSITE_DATASETS:
        paths = [EXISTING_DATASETS[part] for part in COMPOSITE_DATASETS[dataset_id]]
    elif dataset_id in EXISTING_DATASETS:
        paths = [EXISTING_DATASETS[dataset_id]]
    else:
        paths = [Path(dataset_id)]

    for p in paths:
        if not p.exists():
            raise FileNotFoundError(f"Resolved dataset path does not exist for '{dataset_id}': {p}")
    return paths


def _load_file_records(path: Path) -> List[Dict[str, Any]]:
    """Load CSV or JSON records with canonical numeric typing."""
    if path.suffix.lower() == ".csv":
        records: List[Dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rec: Dict[str, Any] = dict(row)
                if "quantity" in rec and rec["quantity"] != "":
                    try:
                        rec["quantity"] = int(rec["quantity"])
                    except ValueError:
                        pass
                for price_col in ("unit_price", "total_amount"):
                    if price_col in rec and rec[price_col] != "":
                        try:
                            rec[price_col] = float(rec[price_col])
                        except ValueError:
                            pass
                records.append(rec)
        return records

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        return data["data"]
    return [data]


def load_dataset_records(dataset_id: str) -> List[Dict[str, Any]]:
    """Load all records for a single or composite dataset_id in deterministic order."""
    paths = resolve_dataset_paths(dataset_id)
    combined: List[Dict[str, Any]] = []
    for p in paths:
        combined.extend(_load_file_records(p))
    return combined
