"""Canonical contract validation & domain-neutrality test suite.

Validates:
1. All JSON Schemas under packages/contracts/schemas/ are valid Draft 2020-12 schemas.
2. Core contract schemas contain zero domain-specific (visa/GVC/VFS/Japan) hardcoding.
3. Valid sanitized fixtures pass schema validation.
4. Negative fixtures (e.g., unredacted DiscoveryPackage) fail schema validation.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = REPO_ROOT / "packages" / "contracts" / "schemas"
FIXTURES_DIR = REPO_ROOT / "packages" / "contracts" / "fixtures"

FORBIDDEN_DOMAIN_TERMS = [
    r"\bgvc\b",
    r"\bvfs\b",
    r"\bvisa\b",
    r"\bpassport\b",
    r"\bembassy\b",
    r"\bjapan\b",
    r"\bgreece\b",
    r"\baustria\b",
]


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def run_tests() -> int:
    failures: list[str] = []

    discovery_schema_path = SCHEMAS_DIR / "discovery-package.schema.json"
    workflow_schema_path = SCHEMAS_DIR / "workflow-spec.schema.json"

    schemas = {
        "DiscoveryPackage": load_json(discovery_schema_path),
        "WorkflowSpec": load_json(workflow_schema_path),
    }

    # 1. Meta-schema validation (Draft 2020-12)
    for name, schema in schemas.items():
        try:
            Draft202012Validator.check_schema(schema)
            print(f"[PASS] Schema valid (Draft 2020-12): {name}")
        except Exception as exc:
            failures.append(f"Schema {name} invalid: {exc}")

    # 2. Domain-neutrality check on core schemas
    for schema_file in SCHEMAS_DIR.glob("*.schema.json"):
        raw = schema_file.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_DOMAIN_TERMS:
            if re.search(pattern, raw, flags=re.IGNORECASE):
                failures.append(
                    f"Domain leakage detected in {schema_file.name}: matched '{pattern}'"
                )
        if not any(schema_file.name in f for f in failures):
            print(f"[PASS] Domain-neutrality verified: {schema_file.name}")

    # 3. Positive fixture checks
    valid_cases = [
        ("DiscoveryPackage", schemas["DiscoveryPackage"], FIXTURES_DIR / "discovery-package.valid.sample.json"),
        ("WorkflowSpec", schemas["WorkflowSpec"], FIXTURES_DIR / "workflow-spec.valid.sample.json"),
    ]
    for name, schema, fixture_path in valid_cases:
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        data = load_json(fixture_path)
        try:
            validator.validate(data)
            print(f"[PASS] Valid fixture accepted: {fixture_path.name}")
        except ValidationError as exc:
            failures.append(f"Valid fixture {fixture_path.name} failed {name}: {exc.message}")

    # 4. Negative fixture checks (unredacted package MUST fail)
    invalid_path = FIXTURES_DIR / "discovery-package.invalid.unredacted.json"
    validator = Draft202012Validator(schemas["DiscoveryPackage"], format_checker=Draft202012Validator.FORMAT_CHECKER)
    try:
        validator.validate(load_json(invalid_path))
        failures.append(f"Negative fixture {invalid_path.name} unexpectedly passed validation!")
    except ValidationError:
        print(f"[PASS] Negative fixture rejected as expected: {invalid_path.name}")

    if failures:
        print("\nFAILURES:")
        for msg in failures:
            print(f" - {msg}")
        return 1

    print("\nALL CONTRACT VALIDATION TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
