"""Canonical contract validation & domain-neutrality test suite.

Validates:
1. All 6 JSON Schemas under packages/contracts/schemas/ are valid Draft 2020-12 schemas.
2. Core contract schemas contain zero domain-specific (visa/GVC/VFS/Japan) hardcoding.
3. All valid sanitized fixtures pass schema validation.
4. Negative fixtures (unredacted DiscoveryPackage, plaintext secret in WorkerContract) fail validation.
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

CONTRACT_MAP = {
    "DiscoveryPackage": "discovery-package.schema.json",
    "WorkflowSpec": "workflow-spec.schema.json",
    "AutomationDomain": "automation-domain.schema.json",
    "PortalContext": "portal-context.schema.json",
    "ExecutionTask": "execution-task.schema.json",
    "WorkerContract": "worker-contract.schema.json",
}


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def run_tests() -> int:
    failures: list[str] = []
    schemas: dict[str, dict] = {}

    # 1. Meta-schema validation (Draft 2020-12)
    for name, filename in CONTRACT_MAP.items():
        schema = load_json(SCHEMAS_DIR / filename)
        schemas[name] = schema
        try:
            Draft202012Validator.check_schema(schema)
            print(f"[PASS] Schema valid (Draft 2020-12): {name}")
        except Exception as exc:
            failures.append(f"Schema {name} invalid: {exc}")

    # 2. Domain-neutrality check on all core schemas
    for schema_file in sorted(SCHEMAS_DIR.glob("*.schema.json")):
        raw = schema_file.read_text(encoding="utf-8")
        leaked = False
        for pattern in FORBIDDEN_DOMAIN_TERMS:
            if re.search(pattern, raw, flags=re.IGNORECASE):
                failures.append(f"Domain leakage detected in {schema_file.name}: matched '{pattern}'")
                leaked = True
        if not leaked:
            print(f"[PASS] Domain-neutrality verified: {schema_file.name}")

    # 3. Positive fixture checks
    valid_cases = [
        ("DiscoveryPackage", "discovery-package.valid.sample.json"),
        ("WorkflowSpec", "workflow-spec.valid.sample.json"),
        ("AutomationDomain", "automation-domain.valid.sample.json"),
        ("PortalContext", "portal-context.valid.sample.json"),
        ("ExecutionTask", "execution-task.valid.sample.json"),
        ("WorkerContract", "worker-contract.valid.sample.json"),
    ]
    for name, fixture_name in valid_cases:
        validator = Draft202012Validator(schemas[name], format_checker=Draft202012Validator.FORMAT_CHECKER)
        try:
            validator.validate(load_json(FIXTURES_DIR / fixture_name))
            print(f"[PASS] Valid fixture accepted: {fixture_name}")
        except ValidationError as exc:
            failures.append(f"Valid fixture {fixture_name} failed {name}: {exc.message}")

    # 4. Negative fixture checks
    negative_cases = [
        ("DiscoveryPackage", "discovery-package.invalid.unredacted.json"),
        ("WorkerContract", "worker-contract.invalid.plaintext-credential.json"),
    ]
    for name, fixture_name in negative_cases:
        validator = Draft202012Validator(schemas[name], format_checker=Draft202012Validator.FORMAT_CHECKER)
        try:
            validator.validate(load_json(FIXTURES_DIR / fixture_name))
            failures.append(f"Negative fixture {fixture_name} unexpectedly passed {name}!")
        except ValidationError:
            print(f"[PASS] Negative fixture rejected as expected: {fixture_name}")

    if failures:
        print("\nFAILURES:")
        for msg in failures:
            print(f" - {msg}")
        return 1

    print("\nALL 20 CONTRACT VALIDATION TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
