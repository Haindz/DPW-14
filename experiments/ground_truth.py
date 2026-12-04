"""Ground truth preparation and independent semantic business-rule evaluator.

Reuses existing CampusFlow reference entities from Layer 1 (`api.app.generator` and
`api.app.models`) without relying on `CanteenTransactionContract` to determine
business truth. Stores traceability and expected outcomes in a sidecar manifest
without altering the canonical 15-field schema.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from . import LAYER1_DIR, compute_canonical_sha256

if str(LAYER1_DIR) not in sys.path:
    sys.path.insert(0, str(LAYER1_DIR))

from api.app.generator import (  # noqa: E402
    CANTEEN_STALLS,
    PAYMENT_METHODS,
    PAYMENT_STATUSES,
    STUDENTS,
)
from api.app.models import (  # noqa: E402
    CampusMajorEnum,
    ItemCategoryEnum,
    SourceChannelEnum,
)

# Authoritative reference maps derived directly from Layer 1 generator & model specs
STUDENT_REFERENCE: Dict[str, Tuple[str, str]] = {
    s["student_id"]: (
        s["student_name"],
        s["campus_major"].value if hasattr(s["campus_major"], "value") else str(s["campus_major"]),
    )
    for s in STUDENTS
}

STALL_REFERENCE: Dict[str, str] = {
    st["stall_id"]: st["stall_name"] for st in CANTEEN_STALLS
}

MENU_REFERENCE: Dict[Tuple[str, str], Tuple[str, float]] = {
    (st["stall_id"], m["item_name"]): (
        m["item_category"].value if hasattr(m["item_category"], "value") else str(m["item_category"]),
        float(m["unit_price"]),
    )
    for st in CANTEEN_STALLS
    for m in st["menus"]
}

ALL_KNOWN_MENU_ITEMS: Set[str] = {
    m["item_name"] for st in CANTEEN_STALLS for m in st["menus"]
}

VALID_CAMPUS_MAJORS: Set[str] = {e.value for e in CampusMajorEnum}
VALID_ITEM_CATEGORIES: Set[str] = {e.value for e in ItemCategoryEnum}
VALID_SOURCE_CHANNELS: Set[str] = {e.value for e in SourceChannelEnum}
VALID_PAYMENT_METHODS: Set[str] = {
    pm.value if hasattr(pm, "value") else str(pm) for pm in PAYMENT_METHODS
}
VALID_PAYMENT_STATUSES: Set[str] = {
    ps.value if hasattr(ps, "value") else str(ps) for ps in PAYMENT_STATUSES
}

TXN_ID_REGEX = re.compile(r"^TXN-[0-9]{8}-[A-Z0-9]{5}$")
STUDENT_ID_REGEX = re.compile(r"^STD-\d{4}-\d{3}$")
STALL_ID_REGEX = re.compile(r"^STALL-\d{2}$")
ISO_UTC_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")

CANONICAL_FIELDS: List[str] = [
    "transaction_id",
    "timestamp",
    "student_id",
    "student_name",
    "campus_major",
    "canteen_stall_id",
    "canteen_stall_name",
    "item_name",
    "item_category",
    "quantity",
    "unit_price",
    "total_amount",
    "payment_method",
    "payment_status",
    "source_channel",
]


def _is_valid_uuid4(val: Any) -> bool:
    try:
        parsed = uuid.UUID(str(val))
        return parsed.version == 4 and str(parsed).lower() == str(val).lower()
    except (ValueError, AttributeError, TypeError):
        return False


def parse_iso_utc(ts_value: Any) -> Optional[datetime]:
    """Parse canonical ISO-8601 UTC timestamp string ending in 'Z'."""
    if not isinstance(ts_value, str) or not ISO_UTC_REGEX.match(ts_value):
        return None
    try:
        return datetime.fromisoformat(ts_value.replace("Z", "+00:00"))
    except ValueError:
        return None


def evaluate_record_against_rules(
    record: Dict[str, Any],
    seen_txn_ids: Optional[Set[str]] = None,
    reference_time: Optional[datetime] = None,
    actual_arrival_time: Optional[datetime] = None,
    max_staleness_seconds: int = 86400,
    max_future_skew_seconds: int = 300,
) -> Dict[str, Any]:
    """Independently evaluate a record against CampusFlow E1-E4 business rules.

    Does NOT call CanteenTransactionContract; evaluates completeness, enum domains,
    numeric bounds, arithmetic consistency, catalog menu prices, student/stall
    referential integrity, uniqueness, and timeliness/arrival SLA independently.
    """
    violations: List[Dict[str, str]] = []

    # 1. E2 Completeness: distinguish missing key (field) vs missing value (None / empty string)
    for field in CANONICAL_FIELDS:
        if field not in record:
            violations.append({
                "dimension": "E2",
                "code": "E2_MISSING_FIELD",
                "field": field,
            })
        else:
            val = record.get(field)
            if val is None or (isinstance(val, str) and val.strip() == ""):
                violations.append({
                    "dimension": "E2",
                    "code": "E2_MISSING_VALUE",
                    "field": field,
                })

    # 2. Structural & Domain checks (independent of Pydantic validator)
    txn_id = record.get("transaction_id")
    if isinstance(txn_id, str) and txn_id.strip() != "":
        if not (TXN_ID_REGEX.match(txn_id) or _is_valid_uuid4(txn_id)):
            violations.append({
                "dimension": "E1",
                "code": "E1_INVALID_TXN_ID_FORMAT",
                "field": "transaction_id",
            })

    if record.get("campus_major") not in VALID_CAMPUS_MAJORS and record.get("campus_major") not in (None, ""):
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_ENUM",
            "field": "campus_major",
        })
    if record.get("item_category") not in VALID_ITEM_CATEGORIES and record.get("item_category") not in (None, ""):
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_ENUM",
            "field": "item_category",
        })
    if record.get("payment_method") not in VALID_PAYMENT_METHODS and record.get("payment_method") not in (None, ""):
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_ENUM",
            "field": "payment_method",
        })
    if record.get("payment_status") not in VALID_PAYMENT_STATUSES and record.get("payment_status") not in (None, ""):
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_ENUM",
            "field": "payment_status",
        })
    if record.get("source_channel") not in VALID_SOURCE_CHANNELS and record.get("source_channel") not in (None, ""):
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_ENUM",
            "field": "source_channel",
        })

    # 3. E1 Accuracy: quantity, unit_price, total_amount arithmetic & menu price/catalog truth
    qty = record.get("quantity")
    unit_price = record.get("unit_price")
    total_amount = record.get("total_amount")
    stall_id = record.get("canteen_stall_id")
    item_name = record.get("item_name")

    if "quantity" in record and record.get("quantity") is not None:
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1 or qty > 50:
            violations.append({
                "dimension": "E1",
                "code": "E1_OUT_OF_RANGE_QTY",
                "field": "quantity",
            })

    if "unit_price" in record and record.get("unit_price") is not None:
        if isinstance(unit_price, bool) or not isinstance(unit_price, (int, float)) or unit_price < 1000.0 or unit_price > 200000.0:
            violations.append({
                "dimension": "E1",
                "code": "E1_INVALID_UNIT_PRICE",
                "field": "unit_price",
            })

    if (
        not isinstance(qty, bool)
        and isinstance(qty, int)
        and not isinstance(unit_price, bool)
        and isinstance(unit_price, (int, float))
        and not isinstance(total_amount, bool)
        and isinstance(total_amount, (int, float))
    ):
        expected_total = round(qty * float(unit_price), 2)
        if abs(float(total_amount) - expected_total) > 0.01:
            violations.append({
                "dimension": "E1",
                "code": "E1_ARITHMETIC_TOTAL_MISMATCH",
                "field": "total_amount",
            })

    # P0-5: Check menu catalog truth explicitly (do NOT silently skip unknown items!)
    if isinstance(item_name, str) and item_name.strip() != "":
        if (stall_id, item_name) in MENU_REFERENCE:
            expected_cat, expected_price = MENU_REFERENCE[(stall_id, item_name)]
            if isinstance(unit_price, (int, float)) and not isinstance(unit_price, bool):
                if abs(float(unit_price) - expected_price) > 0.01:
                    violations.append({
                        "dimension": "E1",
                        "code": "E1_SEMANTIC_PRICE_MISMATCH",
                        "field": "unit_price",
                    })
            if record.get("item_category") != expected_cat:
                violations.append({
                    "dimension": "E3",
                    "code": "E3_ITEM_CATEGORY_MISMATCH",
                    "field": "item_category",
                })
        elif item_name in ALL_KNOWN_MENU_ITEMS:
            # Known item, but registered under a different canteen stall
            violations.append({
                "dimension": "E3",
                "code": "E3_MENU_STALL_MISMATCH",
                "field": "item_name",
            })
        else:
            # Completely unrecognized item_name not present in any stall catalog
            violations.append({
                "dimension": "E1",
                "code": "E1_UNKNOWN_MENU_ITEM",
                "field": "item_name",
            })

    # 4. E3 Consistency: referential integrity & duplicate transaction_id
    student_id = record.get("student_id")
    if isinstance(student_id, str) and student_id.strip() != "":
        if student_id in STUDENT_REFERENCE:
            exp_name, exp_major = STUDENT_REFERENCE[student_id]
            if record.get("student_name") != exp_name:
                violations.append({
                    "dimension": "E3",
                    "code": "E3_STUDENT_NAME_MISMATCH",
                    "field": "student_name",
                })
            if record.get("campus_major") != exp_major:
                violations.append({
                    "dimension": "E3",
                    "code": "E3_STUDENT_MAJOR_MISMATCH",
                    "field": "campus_major",
                })
        else:
            violations.append({
                "dimension": "E3",
                "code": "E3_UNKNOWN_STUDENT_ID",
                "field": "student_id",
            })

    if isinstance(stall_id, str) and stall_id.strip() != "":
        if stall_id in STALL_REFERENCE:
            if record.get("canteen_stall_name") != STALL_REFERENCE[stall_id]:
                violations.append({
                    "dimension": "E3",
                    "code": "E3_STALL_NAME_MISMATCH",
                    "field": "canteen_stall_name",
                })
        else:
            violations.append({
                "dimension": "E3",
                "code": "E3_UNKNOWN_STALL_ID",
                "field": "canteen_stall_id",
            })

    if seen_txn_ids is not None and isinstance(txn_id, str) and txn_id.strip() != "":
        if txn_id in seen_txn_ids:
            violations.append({
                "dimension": "E3",
                "code": "E3_DUPLICATE_TRANSACTION_ID",
                "field": "transaction_id",
            })
        else:
            seen_txn_ids.add(txn_id)

    # 5. E4 Timeliness: event time vs arrival/reference SLA + TXN date alignment
    ts_raw = record.get("timestamp")
    ts_dt = parse_iso_utc(ts_raw)
    arrival_lag_seconds: Optional[float] = None

    if ts_raw not in (None, "") and ts_dt is None:
        violations.append({
            "dimension": "E1",
            "code": "E1_INVALID_TIMESTAMP_FORMAT",
            "field": "timestamp",
        })
    elif ts_dt is not None:
        if isinstance(txn_id, str) and TXN_ID_REGEX.match(txn_id):
            txn_date_part = txn_id.split("-")[1]
            ts_date_part = ts_dt.strftime("%Y%m%d")
            if txn_date_part != ts_date_part:
                violations.append({
                    "dimension": "E4",
                    "code": "E4_TXN_DATE_MISMATCH",
                    "field": "timestamp",
                })

        arrival_ref = actual_arrival_time or reference_time
        if arrival_ref is not None:
            ref_utc = arrival_ref if arrival_ref.tzinfo else arrival_ref.replace(tzinfo=timezone.utc)
            arrival_lag_seconds = round((ref_utc - ts_dt).total_seconds(), 3)
            if arrival_lag_seconds > max_staleness_seconds:
                violations.append({
                    "dimension": "E4",
                    "code": "E4_DELAYED_ARRIVAL",
                    "field": "timestamp",
                })
            elif arrival_lag_seconds < -max_future_skew_seconds:
                violations.append({
                    "dimension": "E4",
                    "code": "E4_FUTURE_EVENT_TIMESTAMP",
                    "field": "timestamp",
                })

    return {
        "business_valid": len(violations) == 0,
        "violations": violations,
        "arrival_lag_seconds": arrival_lag_seconds,
    }


def build_ground_truth_entry(
    record: Dict[str, Any],
    index: int,
    expected_valid: bool = True,
    fault_dimension: Optional[str] = None,
    fault_type: Optional[str] = None,
    violations: Optional[List[Dict[str, str]]] = None,
    original_transaction_id: Optional[str] = None,
    injection_id: Optional[str] = None,
    expected_error_fields: Optional[List[str]] = None,
    expected_silver_retained: Optional[bool] = None,
    omitted: bool = False,
    timeliness_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a canonical sidecar ground-truth entry for an experiment record."""
    txn_id = record.get("transaction_id")
    if expected_silver_retained is None:
        expected_silver_retained = (
            expected_valid
            and not omitted
            and record.get("payment_status") != "FAILED"
        )

    all_violations = list(violations or [])
    if not all_violations and fault_dimension and fault_type:
        fields = expected_error_fields or ["record"]
        all_violations = [
            {"dimension": fault_dimension, "code": fault_type, "field": f}
            for f in fields
        ]

    qty = record.get("quantity")
    uprice = record.get("unit_price")
    expected_total = (
        round(int(qty) * float(uprice), 2)
        if isinstance(qty, int) and not isinstance(qty, bool)
        and isinstance(uprice, (int, float)) and not isinstance(uprice, bool)
        else None
    )
    menu_info = MENU_REFERENCE.get((record.get("canteen_stall_id"), record.get("item_name")))

    return {
        "record_index": index,
        "transaction_id": txn_id,
        "original_transaction_id": original_transaction_id or txn_id,
        "injection_id": injection_id,
        "source_channel": record.get("source_channel"),
        "expected_valid": expected_valid,
        "omitted": omitted,
        "fault_dimension": fault_dimension,
        "fault_type": fault_type,
        "violations": all_violations,
        "expected_error_fields": sorted(set(expected_error_fields or [v["field"] for v in all_violations])),
        "expected_silver_retained": expected_silver_retained,
        "timeliness_metadata": timeliness_metadata or {},
        "reference_values": {
            "expected_student_name": STUDENT_REFERENCE.get(record.get("student_id"), (None, None))[0],
            "expected_campus_major": STUDENT_REFERENCE.get(record.get("student_id"), (None, None))[1],
            "expected_stall_name": STALL_REFERENCE.get(record.get("canteen_stall_id")),
            "expected_menu_category": menu_info[0] if menu_info else None,
            "expected_menu_unit_price": menu_info[1] if menu_info else None,
            "expected_total_amount": expected_total,
        },
    }


def generate_baseline_ground_truth(
    records: List[Dict[str, Any]],
    dataset_id: str,
    reference_time: Optional[datetime] = None,
    max_staleness_seconds: int = 86400,
) -> Dict[str, Any]:
    """Build a complete ground-truth manifest for a baseline dataset."""
    seen_ids: Set[str] = set()
    entries: List[Dict[str, Any]] = []
    valid_count = 0

    for idx, rec in enumerate(records, start=1):
        eval_res = evaluate_record_against_rules(
            rec,
            seen_txn_ids=seen_ids,
            reference_time=reference_time,
            max_staleness_seconds=max_staleness_seconds,
        )
        violations = eval_res["violations"]
        is_valid = eval_res["business_valid"]
        if is_valid:
            valid_count += 1

        timeliness_meta: Dict[str, Any] = {}
        if reference_time is not None:
            ref_str = (
                reference_time.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if reference_time.tzinfo
                else reference_time.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            )
            timeliness_meta = {
                "event_timestamp": rec.get("timestamp"),
                "actual_arrival_timestamp": ref_str,
                "batch_reference_time": ref_str,
                "arrival_lag_seconds": eval_res["arrival_lag_seconds"],
                "max_staleness_seconds": max_staleness_seconds,
                "delay_measurement_mode": "reference_window",
            }

        entries.append(
            build_ground_truth_entry(
                record=rec,
                index=idx,
                expected_valid=is_valid,
                fault_dimension=violations[0]["dimension"] if violations else None,
                fault_type=violations[0]["code"] if violations else None,
                violations=violations,
                expected_error_fields=[v["field"] for v in violations],
                timeliness_metadata=timeliness_meta,
            )
        )

    return {
        "dataset_id": dataset_id,
        "input_checksum_sha256": compute_canonical_sha256(records),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_records": len(records),
        "expected_valid_count": valid_count,
        "expected_invalid_count": len(records) - valid_count,
        "omitted_count": 0,
        "records": entries,
    }


def reconcile_expected_vs_observed_ids(
    manifest: Dict[str, Any],
    observed_records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Reconcile expected baseline transaction IDs against observed input IDs (Dataset-level E2)."""
    gt_entries = manifest.get("records", [])
    expected_count = len(gt_entries)
    observed_count = len(observed_records)

    expected_orig_ids = [
        str(e.get("original_transaction_id"))
        for e in gt_entries
        if e.get("original_transaction_id") is not None
    ]
    omitted_entries = [e for e in gt_entries if e.get("omitted", False)]
    omitted_ids = [str(e.get("original_transaction_id")) for e in omitted_entries]

    # Match observed IDs against non-omitted expected IDs + handle duplicate/missing ID cases
    observed_id_set = {str(r.get("transaction_id")) for r in observed_records if r.get("transaction_id")}
    present_expected_ids = {
        str(e.get("transaction_id"))
        for e in gt_entries
        if not e.get("omitted", False) and e.get("transaction_id")
    }
    unaccounted_missing = sorted(
        set(expected_orig_ids) - set(omitted_ids) - observed_id_set - {
            str(e.get("original_transaction_id"))
            for e in gt_entries
            if not e.get("omitted", False)
            and (
                e.get("transaction_id") != e.get("original_transaction_id")
                or e.get("transaction_id") in (None, "")
            )
        }
    )

    omission_count = max(len(omitted_entries), expected_count - observed_count)
    completeness_rate = round(observed_count / expected_count, 4) if expected_count > 0 else None

    return {
        "unit_of_analysis": "dataset_level",
        "reconciliation_method": "expected_vs_observed_transaction_id_set",
        "expected_count": expected_count,
        "observed_count": observed_count,
        "omission_count": omission_count,
        "completeness_rate": completeness_rate,
        "omitted_transaction_ids": omitted_ids,
        "unaccounted_missing_ids": unaccounted_missing,
        "expected_present_ids_count": len(present_expected_ids),
    }


def save_ground_truth_manifest(manifest: Dict[str, Any], output_path: Path) -> Path:
    """Persist a ground-truth manifest to JSON."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    return out
