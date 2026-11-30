"""
CampusFlow Batch Validator Engine — Layer 2: Processing & Storage
Phase 2.1: Data Contract & Dead-Letter Quarantine Engine
Supports CSV, JSON Array, Single JSON Object, and REST API Wrapper
"""

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple, Union

from pydantic import ValidationError

try:
    from .contract import CanteenTransactionContract
except (ImportError, ModuleNotFoundError, ValueError):
    try:
        from plugins.validation.contract import CanteenTransactionContract
    except (ImportError, ModuleNotFoundError, ValueError):
        try:
            from validation.contract import CanteenTransactionContract
        except ModuleNotFoundError:
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            from validation.contract import CanteenTransactionContract


class BatchValidator:
    """Batch validation engine with dead-letter quarantine and audit reporting."""

    def __init__(self, batch_id: Optional[str] = None):
        self.batch_id = batch_id or f"BATCH-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    def load_records(self, input_path: Union[str, Path]) -> List[Dict[str, Any]]:
        """
        Load records from CSV or JSON file.
        Supports:
          - CSV with header
          - JSON Array ([{...}, ...])
          - Single JSON Object ({...})
          - REST API Wrapper ({"status": "...", "data": [...]})
        """
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")

        # Check file extension or content format
        suffix = path.suffix.lower()
        if suffix == ".csv":
            return self._load_csv(path)
        elif suffix in (".json", ".js"):
            return self._load_json(path)
        else:
            # Fallback probe by reading first non-whitespace character
            with open(path, "r", encoding="utf-8") as f:
                first_char = f.read(1024).strip()
            if first_char.startswith("{") or first_char.startswith("["):
                return self._load_json(path)
            else:
                return self._load_csv(path)

    def _load_csv(self, path: Path) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames is None:
                    return []
                for row in reader:
                    converted: Dict[str, Any] = dict(row)
                    # Pre-convert numeric strings to python types if applicable
                    if "quantity" in converted and converted["quantity"] != "":
                        try:
                            converted["quantity"] = int(converted["quantity"])
                        except ValueError:
                            pass
                    if "unit_price" in converted and converted["unit_price"] != "":
                        try:
                            converted["unit_price"] = float(converted["unit_price"])
                        except ValueError:
                            pass
                    if "total_amount" in converted and converted["total_amount"] != "":
                        try:
                            converted["total_amount"] = float(converted["total_amount"])
                        except ValueError:
                            pass
                    records.append(converted)
        except Exception as e:
            raise ValueError(f"Failed to read CSV input from '{path}': {e}") from e
        return records

    def _load_json(self, path: Path) -> List[Dict[str, Any]]:
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = json.load(f)
        except Exception as e:
            raise ValueError(f"Failed to parse JSON input from '{path}': {e}") from e

        if isinstance(content, list):
            # A. JSON Array
            return content
        elif isinstance(content, dict):
            if "data" in content and isinstance(content["data"], list):
                # C. REST API Wrapper
                return content["data"]
            else:
                # B. Single JSON Object
                return [content]
        else:
            raise ValueError(
                f"Unsupported JSON structure in '{path}': expected list or dict, got {type(content).__name__}"
            )

    def validate_record(
        self, raw_record: Dict[str, Any], index: int = 1
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Validate a single transaction record against CanteenTransactionContract.
        Returns:
          (valid_record, None) if valid
          (None, quarantine_record) if invalid
        """
        try:
            model = CanteenTransactionContract(**raw_record)
            return model.model_dump(mode="json"), None
        except ValidationError as val_err:
            error_reasons = []
            for err in val_err.errors():
                loc = err.get("loc", ())
                field_name = str(loc[-1]) if loc else "record"
                error_reasons.append({
                    "field": field_name,
                    "message": err.get("msg", ""),
                    "type": err.get("type", ""),
                })
            quarantine = {
                "record": raw_record,
                "error_reasons": error_reasons,
                "rejected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "source_record": index,
            }
            return None, quarantine
        except Exception as exc:
            quarantine = {
                "record": raw_record,
                "error_reasons": [
                    {
                        "field": "record",
                        "message": str(exc),
                        "type": type(exc).__name__,
                    }
                ],
                "rejected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "source_record": index,
            }
            return None, quarantine

    def validate_records(
        self, records: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """
        Validate a list of raw records independently.
        Returns:
          (valid_records, quarantined_records, audit_report)
        """
        valid_records: List[Dict[str, Any]] = []
        quarantined_records: List[Dict[str, Any]] = []

        for idx, rec in enumerate(records, start=1):
            valid_rec, quarantine_rec = self.validate_record(rec, index=idx)
            if valid_rec is not None:
                valid_records.append(valid_rec)
            elif quarantine_rec is not None:
                quarantined_records.append(quarantine_rec)

        total_records = len(records)
        quarantined_count = len(quarantined_records)
        valid_count = len(valid_records)

        error_rate_percent = (
            round((quarantined_count / total_records) * 100.0, 2)
            if total_records > 0
            else 0.0
        )

        audit_report = {
            "batch_id": self.batch_id,
            "total_records": total_records,
            "valid_records": valid_count,
            "quarantined_records": quarantined_count,
            "error_rate_percent": error_rate_percent,
            "status": "PASSED",
        }

        return valid_records, quarantined_records, audit_report

    def process_file(
        self,
        input_file: Union[str, Path],
        out_valid: Union[str, Path],
        out_quarantine: Union[str, Path],
        out_report: Union[str, Path],
    ) -> Dict[str, Any]:
        """
        Read input file, validate records, write outputs, and return audit report.
        """
        records = self.load_records(input_file)
        valid_records, quarantined_records, audit_report = self.validate_records(records)

        # Ensure parent directories exist
        for out_path in (out_valid, out_quarantine, out_report):
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

        # Write valid records JSON
        with open(out_valid, "w", encoding="utf-8") as f:
            json.dump(valid_records, f, indent=2, ensure_ascii=False)

        # Write quarantine records JSON
        with open(out_quarantine, "w", encoding="utf-8") as f:
            json.dump(quarantined_records, f, indent=2, ensure_ascii=False)

        # Write audit report JSON
        with open(out_report, "w", encoding="utf-8") as f:
            json.dump(audit_report, f, indent=2, ensure_ascii=False)

        return audit_report

    @staticmethod
    def print_summary(
        report: Dict[str, Any],
        input_file: Union[str, Path],
        out_valid: Union[str, Path],
        out_quarantine: Union[str, Path],
        out_report: Union[str, Path],
    ) -> None:
        """Print CLI summary box."""
        filename = os.path.basename(str(input_file))
        summary = f"""========================================
CAMPUSFLOW DATA VALIDATION SUMMARY
========================================
Batch ID          : {report['batch_id']}
Input File        : {filename}
Total Records     : {report['total_records']}
Valid Records     : {report['valid_records']}
Quarantined       : {report['quarantined_records']}
Error Rate        : {report['error_rate_percent']:.2f}%
Status            : {report['status']}
========================================
Valid Output      : {out_valid}
Quarantine Output : {out_quarantine}
Audit Report      : {out_report}
========================================
"""
        print(summary)


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CampusFlow Data Contract & Dead-Letter Quarantine Engine CLI"
    )
    parser.add_argument(
        "--input-file",
        required=True,
        help="Path to input CSV or JSON transaction file",
    )
    parser.add_argument(
        "--out-valid",
        required=True,
        help="Path to save validated valid records JSON",
    )
    parser.add_argument(
        "--out-quarantine",
        required=True,
        help="Path to save invalid quarantine records JSON",
    )
    parser.add_argument(
        "--out-report",
        required=True,
        help="Path to save validation audit report JSON",
    )
    parser.add_argument(
        "--batch-id",
        required=False,
        default=None,
        help="Optional unique batch identifier (default: BATCH-YYYYMMDD-HHMMSS)",
    )
    return parser.parse_args(args)


def main() -> int:
    parsed = parse_args()
    validator = BatchValidator(batch_id=parsed.batch_id)
    try:
        report = validator.process_file(
            input_file=parsed.input_file,
            out_valid=parsed.out_valid,
            out_quarantine=parsed.out_quarantine,
            out_report=parsed.out_report,
        )
        validator.print_summary(
            report=report,
            input_file=parsed.input_file,
            out_valid=parsed.out_valid,
            out_quarantine=parsed.out_quarantine,
            out_report=parsed.out_report,
        )
        return 0
    except Exception as e:
        print(f"ERROR: Batch validation failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
