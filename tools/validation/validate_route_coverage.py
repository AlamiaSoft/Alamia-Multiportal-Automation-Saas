"""Validate 3-layer Appointment Path Coverage & Invariants across all route.json files.

Checks:
1. Valid status enum on every appointment_paths[] entry.
2. Strict bookable guard: bookable=true is forbidden unless status in {WORKFLOW_CAPTURED, E2E_VERIFIED, CONDITIONAL}
   and evidence.package_id is non-empty.
3. Workflow reference integrity: workflow_ref must be 'default' or a declared key in workflow_variants.
4. Policy consistency: otp_policy.requires_pre_otp_captcha must agree with human_verification_checkpoints.
5. Catalog integrity: every non-PENDING path center/type/sub-type must exist in catalog.centers[].
6. Generates synchronized coverage-report.md in domains/visa-appointments/docs/country-workflows/.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
ROUTES_ROOT = REPO_ROOT / "domains" / "visa-appointments" / "routes"
DEFAULT_REPORT_PATH = (
    REPO_ROOT / "domains" / "visa-appointments" / "docs" / "country-workflows" / "coverage-report.md"
)

VALID_PATH_STATUSES = frozenset({
    "CATALOG_OBSERVED",
    "SELECTION_VERIFIED",
    "WORKFLOW_CAPTURED",
    "E2E_VERIFIED",
    "CONDITIONAL",
    "UNAVAILABLE",
    "PENDING",
})
BOOKABLE_ALLOWED_STATUSES = frozenset({"WORKFLOW_CAPTURED", "E2E_VERIFIED", "CONDITIONAL"})


def validate_route_dict(raw: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    route_code = str(raw.get("route_code") or "unknown")
    rc = raw.get("route_config") or {}
    otp_policy = raw.get("otp_policy") or {}

    # 1. Policy consistency: requires_pre_otp_captcha vs human_verification_checkpoints (when checkpoints are declared)
    req_captcha = bool(otp_policy.get("requires_pre_otp_captcha", False))
    if "human_verification_checkpoints" in rc or raw.get("adapter_key") == "vfs":
        checkpoints = rc.get("human_verification_checkpoints") or []
        has_required_captcha_cp = any(
            isinstance(cp, dict)
            and str(cp.get("verification_type") or "").lower() == "captcha"
            and bool(cp.get("required", False))
            for cp in checkpoints
        )
        if req_captcha != has_required_captcha_cp:
            errors.append(
                f"{route_code}: otp_policy.requires_pre_otp_captcha={req_captcha} conflicts with "
                f"human_verification_checkpoints required captcha={has_required_captcha_cp}."
            )

    # Skip appointment_paths checks on non-VFS legacy routes that don't declare catalog/paths yet
    paths = rc.get("appointment_paths")
    if paths is None:
        if raw.get("adapter_key") == "vfs":
            errors.append(f"{route_code}: VFS route is missing route_config.appointment_paths[].")
        return errors

    # Build catalog index for integrity checks
    centers = (rc.get("catalog") or {}).get("centers") or []
    center_map: dict[str, dict[str, Any]] = {str(c.get("code") or ""): c for c in centers}
    variants = rc.get("workflow_variants") or {}
    seen_ids: set[str] = set()

    for idx, p in enumerate(paths):
        if not isinstance(p, dict):
            errors.append(f"{route_code}: appointment_paths[{idx}] must be an object.")
            continue
        pid = str(p.get("path_id") or f"index-{idx}")
        if pid in seen_ids:
            errors.append(f"{route_code}: duplicate path_id '{pid}'.")
        seen_ids.add(pid)

        status = str(p.get("status") or "")
        if status not in VALID_PATH_STATUSES:
            errors.append(f"{route_code}: path '{pid}' has invalid status '{status}'.")

        bookable = bool(p.get("bookable", False))
        evidence = p.get("evidence") or {}
        if bookable:
            if status not in BOOKABLE_ALLOWED_STATUSES:
                errors.append(
                    f"{route_code}: path '{pid}' has bookable=true with unverified status '{status}'."
                )
            if not str(evidence.get("package_id") or "").strip():
                errors.append(f"{route_code}: bookable path '{pid}' is missing evidence.package_id.")

        wf_ref = str(p.get("workflow_ref") or "default")
        if wf_ref != "default" and wf_ref not in variants:
            errors.append(f"{route_code}: path '{pid}' references unknown workflow_ref '{wf_ref}'.")

        c_code = str(p.get("center_code") or "")
        cat_code = str(p.get("appointment_type_code") or "")
        sub_code = p.get("sub_type_code")

        if c_code not in center_map:
            errors.append(f"{route_code}: path '{pid}' references unknown center_code '{c_code}'.")
            continue

        if status == "PENDING" and cat_code == "PENDING":
            continue

        cat_map = {str(cat.get("code") or ""): cat for cat in (center_map[c_code].get("categories") or [])}
        if cat_code not in cat_map:
            errors.append(f"{route_code}: path '{pid}' references unknown appointment_type_code '{cat_code}' on center '{c_code}'.")
            continue

        if sub_code is not None and str(sub_code).strip():
            sub_codes = {str(s.get("code") or "") for s in (cat_map[cat_code].get("subcategories") or [])}
            if str(sub_code) not in sub_codes:
                errors.append(
                    f"{route_code}: path '{pid}' references unknown sub_type_code '{sub_code}' under {c_code}/{cat_code}."
                )

    return errors


def render_coverage_markdown(route_files: list[Path]) -> str:
    lines: list[str] = [
        "# Appointment Path Coverage Report (`P5.1`)",
        "",
        "*Auto-generated by `tools/validation/validate_route_coverage.py`. Do not hand-edit.*",
        "",
        "## Summary Matrix",
        "",
        "| Route | Centers | Tracked Paths | `E2E_VERIFIED` | `WORKFLOW_CAPTURED` | `SELECTION_VERIFIED` | `CATALOG_OBSERVED` | `PENDING` | Bookable |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    detail_sections: list[str] = []

    for rf in route_files:
        raw = json.loads(rf.read_text(encoding="utf-8"))
        rc = raw.get("route_config") or {}
        paths = rc.get("appointment_paths")
        if paths is None:
            continue
        route_code = raw["route_code"]
        centers = (rc.get("catalog") or {}).get("centers") or []
        counts = Counter(str(p.get("status") or "") for p in paths)
        bookable_count = sum(1 for p in paths if p.get("bookable"))
        lines.append(
            f"| **`{route_code}`** | {len(centers)} | {len(paths)} | {counts['E2E_VERIFIED']} | "
            f"{counts['WORKFLOW_CAPTURED']} | {counts['SELECTION_VERIFIED']} | {counts['CATALOG_OBSERVED']} | "
            f"{counts['PENDING']} | **{bookable_count}/{len(paths)}** |"
        )

        sec = [
            f"### `{route_code}` (`{raw.get('origin_region', '')} -> {raw.get('destination_region', '')}`)",
            "",
            "| Path ID | Status | Bookable | Evidence | Notes |",
            "| :--- | :--- | :---: | :--- | :--- |",
        ]
        for p in paths:
            ev = p.get("evidence") or {}
            sec.append(
                f"| `{p.get('path_id')}` | `{p.get('status')}` | {'Yes' if p.get('bookable') else 'No'} | "
                f"`{ev.get('package_id', '')}` | {ev.get('notes', '')} |"
            )
        sec.append("")
        detail_sections.extend(sec)

    lines.extend(["", "---", "", "## Detailed Path Inventory", ""])
    lines.extend(detail_sections)
    return "\n".join(lines).rstrip() + "\n"


def run_negative_self_tests() -> None:
    bad_bookable = {
        "route_code": "vfs-test",
        "adapter_key": "vfs",
        "otp_policy": {"requires_pre_otp_captcha": False},
        "route_config": {
            "catalog": {"centers": [{"code": "C1", "categories": [{"code": "CAT1", "subcategories": []}]}]},
            "appointment_paths": [{
                "path_id": "vfs-test::C1::CAT1::null",
                "center_code": "C1",
                "appointment_type_code": "CAT1",
                "sub_type_code": None,
                "workflow_ref": "default",
                "status": "CATALOG_OBSERVED",
                "bookable": True,
                "evidence": {"package_id": "pkg_1"},
            }],
        },
    }
    errs = validate_route_dict(bad_bookable)
    assert any("unverified status" in e for e in errs), errs

    bad_captcha = {
        "route_code": "vfs-test-captcha",
        "adapter_key": "vfs",
        "otp_policy": {"requires_pre_otp_captcha": True},
        "route_config": {
            "human_verification_checkpoints": [{"verification_type": "captcha", "required": False}],
            "catalog": {"centers": []},
            "appointment_paths": [],
        },
    }
    errs2 = validate_route_dict(bad_captcha)
    assert any("conflicts with" in e for e in errs2), errs2
    print("[PASS] Negative invariant self-tests rejected unverified bookable path & captcha policy mismatch")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-report", action="store_true", help="Write synchronized coverage-report.md")
    args = parser.parse_args()

    run_negative_self_tests()

    route_files = sorted(ROUTES_ROOT.glob("*/route.json"))
    all_errors: list[str] = []
    for rf in route_files:
        raw = json.loads(rf.read_text(encoding="utf-8"))
        errs = validate_route_dict(raw)
        if errs:
            all_errors.extend(errs)
        else:
            print(f"[PASS] Route coverage invariants valid: {raw['route_code']}")

    if all_errors:
        for e in all_errors:
            print(f"[FAIL] {e}")
        return 1

    report_md = render_coverage_markdown(route_files)
    if args.write_report:
        DEFAULT_REPORT_PATH.write_text(report_md, encoding="utf-8")
        print(f"[OK] Wrote synchronized coverage report to {DEFAULT_REPORT_PATH}")
    elif DEFAULT_REPORT_PATH.exists():
        current = DEFAULT_REPORT_PATH.read_text(encoding="utf-8")
        if current.replace("\r\n", "\n") != report_md.replace("\r\n", "\n"):
            print(f"[FAIL] {DEFAULT_REPORT_PATH.name} is out of sync. Run with --write-report.")
            return 1
        print(f"[PASS] {DEFAULT_REPORT_PATH.name} is synchronized with all route.json files")

    print("\nALL ROUTE COVERAGE & PATH INVARIANT TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
