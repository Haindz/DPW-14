#!/usr/bin/env python3
"""
CampusFlow Batch CSV Generator.
Simulates historical canteen transaction dataset conforming to canonical schema.
Strictly adheres to CSV quoting policy (double quotes for spaces/commas) and LF line terminator.
"""
import argparse
import csv
from datetime import datetime
import os
import sys
from pathlib import Path

# Ensure project root is in sys.path so api.app modules can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api.app.generator import generate_transactions
from api.app.models import SourceChannelEnum

CANONICAL_COLUMNS = [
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


def format_csv_value(val: any) -> str:
    """
    Format a value according to CampusFlow CSV contract:
    - Text containing spaces, commas, quotes, or newlines must be enclosed in double quotes.
    - Embedded double quotes are escaped as double-double quotes ("").
    - Values without spaces, commas, quotes, or newlines remain unquoted.
    """
    s = str(val)
    if any(c in s for c in (" ", ",", '"', "\n", "\r")):
        escaped = s.replace('"', '""')
        return f'"{escaped}"'
    return s


def validate_date(date_string: str) -> str:
    """Validate date format YYYY-MM-DD."""
    try:
        parsed = datetime.strptime(date_string, "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{date_string}'. Expected format is YYYY-MM-DD (e.g. 2026-11-21)."
        )


def validate_records(records_value: str) -> int:
    """Validate that records is a positive integer."""
    try:
        val = int(records_value)
        if val <= 0:
            raise ValueError
        return val
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid records count '{records_value}'. Must be a positive integer >= 1."
        )


from typing import Optional

def generate_csv_file(records: int, date_str: str, output_path: str, seed: Optional[int] = None) -> int:
    """
    Generate synthetic transactions and write to CSV according to canonical schema.
    Applies double quoting to any text containing spaces or commas.
    Enforces strict LF ('\\n') line endings.
    Returns the number of written records.
    """
    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    transactions = generate_transactions(
        count=records,
        date_str=date_str,
        source_channel=SourceChannelEnum.CSV_BATCH,
        seed=seed,
    )

    with open(out_file, mode="w", newline="", encoding="utf-8") as f:
        # Write canonical header (LF terminated)
        f.write(",".join(CANONICAL_COLUMNS) + "\n")

        for txn in transactions:
            row = [
                txn.transaction_id,
                txn.timestamp,
                txn.student_id,
                str(txn.student_name),
                str(txn.campus_major.value if hasattr(txn.campus_major, "value") else txn.campus_major),
                txn.canteen_stall_id,
                str(txn.canteen_stall_name),
                str(txn.item_name),
                str(txn.item_category.value if hasattr(txn.item_category, "value") else txn.item_category),
                txn.quantity,
                txn.unit_price,
                txn.total_amount,
                str(txn.payment_method.value if hasattr(txn.payment_method, "value") else txn.payment_method),
                str(txn.payment_status.value if hasattr(txn.payment_status, "value") else txn.payment_status),
                str(txn.source_channel.value if hasattr(txn.source_channel, "value") else txn.source_channel),
            ]
            line = ",".join(format_csv_value(v) for v in row) + "\n"
            f.write(line)

    return len(transactions)


def main():
    parser = argparse.ArgumentParser(
        description="Generate synthetic CampusFlow canteen transaction CSV batch dataset.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--records",
        type=validate_records,
        default=500,
        help="Number of transaction records to generate (positive integer >= 1)",
    )
    parser.add_argument(
        "--date",
        type=validate_date,
        default="2026-11-21",
        help="Transaction date filter in YYYY-MM-DD format",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/batch/canteen_transactions_seed.csv",
        help="Target output CSV file path",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional deterministic random seed for reproducible generation",
    )

    try:
        args = parser.parse_args()
    except SystemExit as e:
        sys.exit(e.code)

    try:
        count = generate_csv_file(
            records=args.records,
            date_str=args.date,
            output_path=args.output,
            seed=args.seed,
        )
        seed_info = f" (seed={args.seed})" if args.seed is not None else ""
        print(f"[SUCCESS] Generated {count} transactions for date {args.date}{seed_info} -> {args.output}")
        sys.exit(0)
    except Exception as exc:
        print(f"[ERROR] Failed to generate CSV: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
