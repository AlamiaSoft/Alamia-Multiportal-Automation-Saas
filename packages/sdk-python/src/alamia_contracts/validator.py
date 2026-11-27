"""Canonical Python contract validator backed directly by packages/contracts/schemas."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "contracts" / "schemas"

SCHEMA_FILES = {
    "DiscoveryPackage": "discovery-package.schema.json",
    "WorkflowSpec": "workflow-spec.schema.json",
    "AutomationDomain": "automation-domain.schema.json",
    "PortalContext": "portal-context.schema.json",
    "ExecutionTask": "execution-task.schema.json",
    "WorkerContract": "worker-contract.schema.json",
}


@lru_cache(maxsize=16)
def get_validator(contract_name: str) -> Draft202012Validator:
    if contract_name not in SCHEMA_FILES:
        raise ValueError(f"Unknown contract '{contract_name}'. Valid: {sorted(SCHEMA_FILES)}")
    schema_path = SCHEMAS_DIR / SCHEMA_FILES[contract_name]
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def validate_contract(contract_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate payload against the canonical JSON Schema; returns payload if valid."""
    get_validator(contract_name).validate(payload)
    return payload
