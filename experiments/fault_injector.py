"""Configurable E1-E4 Fault Injection Framework for CampusFlow.

Reuses existing baseline records (e.g., canteen_transactions_seed.csv or
existing REST/Kafka batches) without creating a duplicate synthetic data
generator. Every injected fault is traceable to its original transaction_id
and stores SHA-256 checksums, profile snapshots, and simulated arrival metadata
in a sidecar ground-truth manifest without adding metadata fields to the
canonical 15-field schema.
"""

from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
import random
from typing import Any, Dict, List, Optional, Tuple

from . import compute_canonical_sha256
from .ground_truth import (
    ALL_KNOWN_MENU_ITEMS,
    CANONICAL_FIELDS,
    MENU_REFERENCE,
    STALL_REFERENCE,
    STUDENT_REFERENCE,
    build_ground_truth_entry,
    parse_iso_utc,
)

FAULT_DIMENSIONS = ("E1", "E2", "E3", "E4")
DEFAULT_BATCH_REFERENCE_TIME = "2026-11-21T20:00:00Z"


@dataclass
class FaultProfile:
    """Configurable fault injection profile for an experiment run."""

    profile_id: str
    description: str
    fault_rate: float = 0.0  # 0.0 .. 1.0
    dimension_weights: Dict[str, float] = field(
        default_factory=lambda: {"E1": 0.25, "E2": 0.25, "E3": 0.25, "E4": 0.25}
    )
    e1_types: List[str] = field(
        default_factory=lambda: [
            "E1_SEMANTIC_PRICE_MISMATCH",
            "E1_SEMANTIC_UNKNOWN_ITEM",
            "E1_ARITHMETIC_TOTAL_MISMATCH",
            "E1_OUT_OF_RANGE_QTY",
            "E1_INVALID_ENUM",
        ]
    )
    e2_types: List[str] = field(
        default_factory=lambda: [
            "E2_MISSING_FIELD",
            "E2_MISSING_VALUE",
            "E2_RECORD_OMISSION",
        ]
    )
    e3_types: List[str] = field(
        default_factory=lambda: [
            "E3_STALL_NAME_MISMATCH",
            "E3_STUDENT_MAJOR_MISMATCH",
            "E3_MENU_STALL_MISMATCH",
            "E3_DUPLICATE_CONFLICT",
        ]
    )
    e4_types: List[str] = field(
        default_factory=lambda: [
            "E4_DELAYED_ARRIVAL",
            "E4_FUTURE_EVENT_TIMESTAMP",
            "E4_TXN_DATE_MISMATCH",
        ]
    )
    staleness_hours: int = 48
    future_skew_hours: int = 24
    max_staleness_seconds: int = 86400
    batch_reference_time: str = DEFAULT_BATCH_REFERENCE_TIME


DEFAULT_FAULT_PROFILES: Dict[str, FaultProfile] = {
    "CLEAN_BASELINE": FaultProfile(
        profile_id="CLEAN_BASELINE",
        description="Baseline profile with 0% injected faults.",
        fault_rate=0.0,
    ),
    "E1_ACCURACY": FaultProfile(
        profile_id="E1_ACCURACY",
        description="E1 Accuracy faults (semantic price/item mismatch + arithmetic/range/enum errors).",
        fault_rate=0.15,
        dimension_weights={"E1": 1.0, "E2": 0.0, "E3": 0.0, "E4": 0.0},
    ),
    "E2_COMPLETENESS": FaultProfile(
        profile_id="E2_COMPLETENESS",
        description="E2 Completeness faults (missing field key, missing value, and record omission).",
        fault_rate=0.15,
        dimension_weights={"E1": 0.0, "E2": 1.0, "E3": 0.0, "E4": 0.0},
    ),
    "E3_CONSISTENCY": FaultProfile(
        profile_id="E3_CONSISTENCY",
        description="E3 Consistency faults (stall/student/menu relational mismatches & clean-donor duplicate conflict).",
        fault_rate=0.15,
        dimension_weights={"E1": 0.0, "E2": 0.0, "E3": 1.0, "E4": 0.0},
    ),
    "E4_TIMELINESS": FaultProfile(
        profile_id="E4_TIMELINESS",
        description="E4 Timeliness faults (simulated delayed arrival lag > SLA, future event timestamp, TXN date mismatch).",
        fault_rate=0.15,
        dimension_weights={"E1": 0.0, "E2": 0.0, "E3": 0.0, "E4": 1.0},
    ),
    "MIXED_E1_E4": FaultProfile(
        profile_id="MIXED_E1_E4",
        description="Balanced multi-dimension fault profile covering E1-E4.",
        fault_rate=0.20,
        dimension_weights={"E1": 0.25, "E2": 0.25, "E3": 0.25, "E4": 0.25},
    ),
}


def _apply_e1_fault(
    rec: Dict[str, Any], fault_type: str, rng: random.Random
) -> Tuple[Dict[str, Any], List[str], str]:
    mutated = deepcopy(rec)
    qty = int(mutated["quantity"]) if isinstance(mutated.get("quantity"), int) else 1

    if fault_type == "E1_SEMANTIC_PRICE_MISMATCH":
        # Corrupt unit_price relative to menu catalog while preserving total_amount = quantity * unit_price
        orig_price = float(mutated["unit_price"])
        delta = 2500.0 if orig_price + 2500.0 <= 200000.0 else -1500.0
        new_price = round(orig_price + delta, 2)
        mutated["unit_price"] = new_price
        mutated["total_amount"] = round(qty * new_price, 2)
        return mutated, ["unit_price"], "E1_SEMANTIC_PRICE_MISMATCH"

    if fault_type == "E1_SEMANTIC_UNKNOWN_ITEM":
        mutated["item_name"] = "Menu Khusus Tidak Terdaftar"
        return mutated, ["item_name"], "E1_SEMANTIC_UNKNOWN_ITEM"

    if fault_type == "E1_ARITHMETIC_TOTAL_MISMATCH":
        mutated["total_amount"] = round(
            float(mutated["total_amount"]) + rng.choice([5000.0, 12500.0]), 2
        )
        return mutated, ["total_amount"], "E1_ARITHMETIC_TOTAL_MISMATCH"

    if fault_type == "E1_OUT_OF_RANGE_QTY":
        mutated["quantity"] = rng.choice([-5, 0, 999])
        return mutated, ["quantity", "total_amount"], "E1_OUT_OF_RANGE_QTY"

    # E1_INVALID_ENUM
    field_choice = rng.choice(["item_category", "payment_method", "payment_status"])
    mutated[field_choice] = "INVALID_VALUE"
    return mutated, [field_choice], "E1_INVALID_ENUM"


def _apply_e2_fault(
    rec: Dict[str, Any], fault_type: str, rng: random.Random
) -> Tuple[Optional[Dict[str, Any]], List[str], str, bool]:
    if fault_type == "E2_RECORD_OMISSION":
        return None, ["record"], "E2_RECORD_OMISSION", True

    mutated = deepcopy(rec)
    target_field = rng.choice(["student_id", "student_name", "item_name", "canteen_stall_id"])

    if fault_type == "E2_MISSING_FIELD":
        # Key removed completely from payload
        mutated.pop(target_field, None)
        return mutated, [target_field], "E2_MISSING_FIELD", False

    # E2_MISSING_VALUE: key kept intact, value nulled or emptied
    mutated[target_field] = rng.choice([None, ""])
    return mutated, [target_field], "E2_MISSING_VALUE", False


def _apply_e3_fault(
    rec: Dict[str, Any],
    fault_type: str,
    rng: random.Random,
    clean_donor: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[str], str]:
    mutated = deepcopy(rec)

    if fault_type == "E3_STALL_NAME_MISMATCH":
        other_stalls = [name for sid, name in STALL_REFERENCE.items() if sid != mutated.get("canteen_stall_id")]
        mutated["canteen_stall_name"] = rng.choice(other_stalls) if other_stalls else "Unknown Stall"
        return mutated, ["canteen_stall_name"], "E3_STALL_NAME_MISMATCH"

    if fault_type == "E3_STUDENT_MAJOR_MISMATCH":
        other_majors = sorted({major for _, major in STUDENT_REFERENCE.values() if major != mutated.get("campus_major")})
        mutated["campus_major"] = rng.choice(other_majors) if other_majors else "Teknik Industri"
        return mutated, ["campus_major"], "E3_STUDENT_MAJOR_MISMATCH"

    if fault_type == "E3_DUPLICATE_CONFLICT" and clean_donor is not None:
        mutated["transaction_id"] = clean_donor["transaction_id"]
        # Mutate payload consistently (preserve total_amount == quantity * unit_price)
        new_qty = (int(mutated["quantity"]) % 5) + 1
        mutated["quantity"] = new_qty
        mutated["total_amount"] = round(new_qty * float(mutated["unit_price"]), 2)
        return mutated, ["transaction_id", "quantity", "total_amount"], "E3_DUPLICATE_CONFLICT"

    # E3_MENU_STALL_MISMATCH (also safe fallback if no clean donor is available at 100% fault rate)
    stall_id = mutated.get("canteen_stall_id")
    foreign_items = [
        item for (sid, item) in MENU_REFERENCE.keys()
        if sid != stall_id and (stall_id, item) not in MENU_REFERENCE
    ]
    if not foreign_items:
        foreign_items = sorted(ALL_KNOWN_MENU_ITEMS - {mutated.get("item_name")})
    mutated["item_name"] = rng.choice(foreign_items)
    return mutated, ["item_name"], "E3_MENU_STALL_MISMATCH"


def _apply_e4_fault(
    rec: Dict[str, Any],
    fault_type: str,
    profile: FaultProfile,
) -> Tuple[Dict[str, Any], List[str], str, Dict[str, Any]]:
    mutated = deepcopy(rec)
    batch_ref_dt = parse_iso_utc(profile.batch_reference_time) or datetime(
        2026, 11, 21, 20, 0, 0, tzinfo=timezone.utc
    )
    event_dt = parse_iso_utc(mutated.get("timestamp")) or datetime(
        2026, 11, 21, 12, 0, 0, tzinfo=timezone.utc
    )

    if fault_type == "E4_DELAYED_ARRIVAL":
        # Simulated late arrival beyond SLA window (staleness_hours > max_staleness_seconds)
        simulated_arrival_dt = batch_ref_dt + timedelta(hours=profile.staleness_hours)
        # Shift event_timestamp back as well so both event-window and arrival-lag reflect staleness
        late_event_dt = batch_ref_dt - timedelta(hours=profile.staleness_hours)
        mutated["timestamp"] = late_event_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        lag_sec = round((simulated_arrival_dt - late_event_dt).total_seconds(), 3)
        meta = {
            "event_timestamp": mutated["timestamp"],
            "simulated_arrival_timestamp": simulated_arrival_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "batch_reference_time": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "arrival_lag_seconds": lag_sec,
            "max_staleness_seconds": profile.max_staleness_seconds,
            "delay_measurement_mode": "simulated_arrival_delay",
        }
        return mutated, ["timestamp"], "E4_DELAYED_ARRIVAL", meta

    if fault_type == "E4_FUTURE_EVENT_TIMESTAMP":
        future_dt = batch_ref_dt + timedelta(hours=profile.future_skew_hours)
        mutated["timestamp"] = future_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        lag_sec = round((batch_ref_dt - future_dt).total_seconds(), 3)
        meta = {
            "event_timestamp": mutated["timestamp"],
            "simulated_arrival_timestamp": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "batch_reference_time": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "arrival_lag_seconds": lag_sec,
            "max_staleness_seconds": profile.max_staleness_seconds,
            "delay_measurement_mode": "simulated_arrival_delay",
        }
        return mutated, ["timestamp"], "E4_FUTURE_EVENT_TIMESTAMP", meta

    # E4_TXN_DATE_MISMATCH
    mismatched_dt = event_dt - timedelta(days=2)
    mutated["timestamp"] = mismatched_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    lag_sec = round((batch_ref_dt - mismatched_dt).total_seconds(), 3)
    meta = {
        "event_timestamp": mutated["timestamp"],
        "simulated_arrival_timestamp": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "batch_reference_time": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "arrival_lag_seconds": lag_sec,
        "max_staleness_seconds": profile.max_staleness_seconds,
        "delay_measurement_mode": "simulated_arrival_delay",
    }
    return mutated, ["timestamp"], "E4_TXN_DATE_MISMATCH", meta


def _build_clean_timeliness_metadata(rec: Dict[str, Any], profile: FaultProfile) -> Dict[str, Any]:
    batch_ref_dt = parse_iso_utc(profile.batch_reference_time) or datetime(
        2026, 11, 21, 20, 0, 0, tzinfo=timezone.utc
    )
    event_dt = parse_iso_utc(rec.get("timestamp"))
    lag_sec = round((batch_ref_dt - event_dt).total_seconds(), 3) if event_dt else None
    return {
        "event_timestamp": rec.get("timestamp"),
        "simulated_arrival_timestamp": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "batch_reference_time": batch_ref_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "arrival_lag_seconds": lag_sec,
        "max_staleness_seconds": profile.max_staleness_seconds,
        "delay_measurement_mode": "simulated_arrival_delay",
    }


def inject_faults(
    baseline_records: List[Dict[str, Any]],
    profile: FaultProfile,
    seed: int,
    experiment_id: str = "EXP-DEFAULT",
    dataset_id: str = "DS-DEFAULT",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Inject configurable E1-E4 faults into baseline records deterministically.

    Preserves canonical 15-field structure on clean/non-key-omitted records and
    builds a traceable ground-truth manifest with SHA-256 checksums and full
    fault profile snapshot.
    """
    rng = random.Random(seed)
    canonical_baseline = [{k: orig.get(k) for k in CANONICAL_FIELDS} for orig in baseline_records]
    input_checksum = compute_canonical_sha256(canonical_baseline)

    total_base = len(canonical_baseline)
    target_faults = min(total_base, max(0, int(round(total_base * profile.fault_rate))))

    selected_indices = set(rng.sample(range(total_base), target_faults)) if target_faults > 0 else set()
    clean_donor_pool = [i for i in range(total_base) if i not in selected_indices]
    active_dims = [d for d in FAULT_DIMENSIONS if profile.dimension_weights.get(d, 0.0) > 0.0]
    dim_weights = [profile.dimension_weights[d] for d in active_dims]

    output_records: List[Dict[str, Any]] = []
    gt_entries: List[Dict[str, Any]] = []
    dimension_counts: Dict[str, int] = {d: 0 for d in FAULT_DIMENSIONS}
    fault_type_counts: Dict[str, int] = {}
    omitted_count = 0
    invalid_present_count = 0

    for idx, clean_rec in enumerate(canonical_baseline):
        orig_txn_id = str(clean_rec.get("transaction_id"))

        if idx not in selected_indices or not active_dims:
            output_records.append(deepcopy(clean_rec))
            gt_entries.append(
                build_ground_truth_entry(
                    record=clean_rec,
                    index=len(output_records),
                    expected_valid=True,
                    original_transaction_id=orig_txn_id,
                    timeliness_metadata=_build_clean_timeliness_metadata(clean_rec, profile),
                )
            )
            continue

        dim = rng.choices(active_dims, weights=dim_weights, k=1)[0]
        injection_id = f"INJ-{experiment_id}-{idx + 1:04d}"
        timeliness_meta: Dict[str, Any] = _build_clean_timeliness_metadata(clean_rec, profile)

        if dim == "E1":
            req_type = rng.choice(profile.e1_types)
            mutated, err_fields, actual_fault_type = _apply_e1_fault(clean_rec, req_type, rng)
            omitted = False
        elif dim == "E2":
            req_type = rng.choice(profile.e2_types)
            mutated, err_fields, actual_fault_type, omitted = _apply_e2_fault(clean_rec, req_type, rng)
        elif dim == "E3":
            req_type = rng.choice(profile.e3_types)
            donor = None
            if req_type == "E3_DUPLICATE_CONFLICT" and clean_donor_pool:
                donor_idx = rng.choice([d_i for d_i in clean_donor_pool if d_i != idx] or clean_donor_pool)
                if donor_idx != idx:
                    donor = canonical_baseline[donor_idx]
            mutated, err_fields, actual_fault_type = _apply_e3_fault(clean_rec, req_type, rng, clean_donor=donor)
            omitted = False
        else:
            req_type = rng.choice(profile.e4_types)
            mutated, err_fields, actual_fault_type, timeliness_meta = _apply_e4_fault(clean_rec, req_type, profile)
            omitted = False

        dimension_counts[dim] += 1
        fault_type_counts[actual_fault_type] = fault_type_counts.get(actual_fault_type, 0) + 1

        if omitted or mutated is None:
            omitted_count += 1
            gt_entries.append(
                build_ground_truth_entry(
                    record=clean_rec,
                    index=-1,
                    expected_valid=False,
                    fault_dimension=dim,
                    fault_type=actual_fault_type,
                    original_transaction_id=orig_txn_id,
                    injection_id=injection_id,
                    expected_error_fields=err_fields,
                    expected_silver_retained=False,
                    omitted=True,
                    timeliness_metadata=timeliness_meta,
                )
            )
            continue

        invalid_present_count += 1
        output_records.append(mutated)
        gt_entries.append(
            build_ground_truth_entry(
                record=mutated,
                index=len(output_records),
                expected_valid=False,
                fault_dimension=dim,
                fault_type=actual_fault_type,
                original_transaction_id=orig_txn_id,
                injection_id=injection_id,
                expected_error_fields=err_fields,
                expected_silver_retained=False,
                omitted=False,
                timeliness_metadata=timeliness_meta,
            )
        )

    injected_checksum = compute_canonical_sha256(output_records)

    manifest = {
        "experiment_id": experiment_id,
        "dataset_id": dataset_id,
        "profile_id": profile.profile_id,
        "fault_profile_snapshot": asdict(profile),
        "seed": seed,
        "batch_reference_time": profile.batch_reference_time,
        "max_staleness_seconds": profile.max_staleness_seconds,
        "input_checksum_sha256": input_checksum,
        "injected_payload_checksum_sha256": injected_checksum,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "baseline_records_count": total_base,
        "output_records_count": len(output_records),
        "expected_valid_count": len(output_records) - invalid_present_count,
        "expected_invalid_count": invalid_present_count,
        "omitted_count": omitted_count,
        "injected_by_dimension": dimension_counts,
        "injected_by_type": fault_type_counts,
        "records": gt_entries,
    }
    return output_records, manifest
