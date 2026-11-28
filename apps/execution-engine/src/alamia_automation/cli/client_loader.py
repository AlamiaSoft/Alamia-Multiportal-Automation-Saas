"""CSV and JSON client/subject data loader with pre-run validation."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

REQUIRED_CLIENT_FIELDS = (
    "firstname",
    "surname",
    "dateofbirth",
    "passportnumber",
    "passport_expiry",
    "email",
    "phone_number",
)


def _normalize_record(raw: dict[str, Any], row_index: int) -> dict[str, Any]:
    cleaned = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in raw.items() if k is not None}
    missing = [f for f in REQUIRED_CLIENT_FIELDS if not cleaned.get(f)]
    if missing:
        raise ValueError(f"Client record #{row_index} missing required fields: {', '.join(missing)}")

    return {
        "firstname": str(cleaned["firstname"]),
        "surname": str(cleaned["surname"]),
        "dateofbirth": str(cleaned["dateofbirth"]),
        "gender": str(cleaned.get("gender", "M")),
        "nationality": str(cleaned.get("nationality", "PK")),
        "passportnumber": str(cleaned["passportnumber"]),
        "passport_expiry": str(cleaned["passport_expiry"]),
        "email": str(cleaned["email"]),
        "phone_prefix": str(cleaned.get("phone_prefix", "+92")),
        "phone_number": str(cleaned["phone_number"]).lstrip("0"),
        "route_code": str(cleaned.get("route_code", "")),
        "location_code": str(cleaned.get("location_code", "")),
        "category_code": str(cleaned.get("category_code", "")),
        "sub_category_code": str(cleaned.get("sub_category_code", "")),
        "date_from": str(cleaned.get("date_from", "")),
        "date_to": str(cleaned.get("date_to", "")),
        "priority": int(cleaned["priority"]) if str(cleaned.get("priority", "")).isdigit() else 100,
    }


def load_clients(path: Path) -> list[dict[str, Any]]:
    """Load and validate client records from either .csv (Excel-friendly) or .json."""
    if not path.exists():
        raise FileNotFoundError(f"Client data file not found: {path}")

    suffix = path.suffix.lower()
    records: list[dict[str, Any]] = []

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for idx, row in enumerate(reader, start=1):
                if not any((v or "").strip() for v in row.values()):
                    continue
                records.append(_normalize_record(row, idx))
    elif suffix == ".json":
        raw_data = json.loads(path.read_text(encoding="utf-8"))
        items = raw_data if isinstance(raw_data, list) else raw_data.get("clients", [])
        if not isinstance(items, list):
            raise ValueError("JSON client file must be a list of client objects or {'clients': [...]}.")
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Client record #{idx} must be a JSON object.")
            records.append(_normalize_record(item, idx))
    else:
        raise ValueError(f"Unsupported client file format '{suffix}'. Use .csv or .json.")

    if not records:
        raise ValueError(f"No client records found in {path}.")
    return records
