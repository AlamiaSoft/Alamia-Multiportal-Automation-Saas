"""Alamia Discovery Studio — Workflow Reconstructor CLI.

Converts a sanitized DiscoveryPackage JSON (exported by the Chrome Extension)
into a schema-validated, domain-neutral draft WorkflowSpec JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from jsonschema import Draft202012Validator

from analyzers import run_analysis_pipeline
from report import render_markdown_report

REPO_ROOT = Path(__file__).resolve().parents[4]
DISCOVERY_SCHEMA_PATH = REPO_ROOT / "packages" / "contracts" / "schemas" / "discovery-package.schema.json"
WORKFLOW_SCHEMA_PATH = REPO_ROOT / "packages" / "contracts" / "schemas" / "workflow-spec.schema.json"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def classify_step_kind(action: dict, requests: list[dict]) -> tuple[str, str]:
    note = (action.get("operator_note") or "").lower()
    url_blob = " ".join([action.get("page_url", "")] + [r.get("url", "") for r in requests]).lower()
    action_type = action.get("type", "")

    if "payment" in note or "pay" in url_blob or "checkout" in url_blob:
        return "payment_checkpoint", "manual_stop"
    if "otp" in note or "mfa" in note or "otp" in url_blob or "verify" in url_blob:
        return "otp_verification", "human_in_the_loop"
    if "captcha" in note or "turnstile" in note or "challenge" in note:
        return "human_intervention", "human_in_the_loop"
    if action_type == "human_checkpoint":
        return "human_intervention", "human_in_the_loop"
    if "login" in note or "auth" in url_blob or "login" in url_blob or "signin" in url_blob:
        return "authentication", "automated_http" if requests else "automated_browser"
    if action_type == "file_upload":
        return "file_upload", "automated_browser"
    if "confirm" in url_blob or "receipt" in url_blob:
        return "confirmation", "automated_http" if requests else "automated_browser"
    if "search" in url_blob or "availability" in url_blob or "slot" in url_blob:
        return "data_extraction", "automated_http" if requests else "automated_browser"
    if action_type == "submit":
        return "form_submission", "automated_http" if requests else "automated_browser"
    return "navigation", "automated_browser"


def reconstruct_workflow(pkg: dict) -> dict:
    actions_by_id = {a["action_id"]: a for a in pkg.get("actions", [])}
    reqs_by_id = {r["request_id"]: r for r in pkg.get("network_events", [])}
    corr_by_action = {c["action_id"]: c for c in pkg.get("correlations", [])}

    steps: list[dict] = []
    transitions: list[dict] = []
    supported_ops: set[str] = set()
    requires_human = False

    seq = 1
    for action in pkg.get("actions", []):
        if action.get("type") in ("input", "annotation"):
            continue

        corr = corr_by_action.get(action["action_id"])
        linked_reqs = [reqs_by_id[rid] for rid in (corr["request_ids"] if corr else []) if rid in reqs_by_id]
        kind, exec_mode = classify_step_kind(action, linked_reqs)

        if exec_mode in ("human_in_the_loop", "manual_stop"):
            requires_human = True
        if kind == "data_extraction":
            supported_ops.update(["availability_monitoring", "search_discovery"])
        if kind == "form_submission":
            supported_ops.add("form_preparation")
        if kind == "confirmation":
            supported_ops.add("confirmation_verification")

        step_id = f"step_{seq:02d}_{kind}"
        seq += 1

        step_name = (
            action.get("operator_note")
            or (action.get("target") or {}).get("label")
            or f"{kind.replace('_', ' ').title()}"
        )

        step: dict = {
            "step_id": step_id,
            "name": str(step_name)[:80],
            "kind": kind,
            "execution_mode": exec_mode,
            "evidence_confidence": corr["confidence"] if corr else (0.95 if action.get("type") == "human_checkpoint" else 0.6),
        }

        if corr:
            step["source_correlation_ids"] = [corr["correlation_id"]]

        if linked_reqs:
            primary = linked_reqs[0]
            parsed = urlparse(primary["url"])
            method = primary["method"]
            if method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                step["endpoint"] = {
                    "method": method,
                    "path_template": parsed.path or "/",
                    "expected_status_codes": [primary["status_code"]] if primary.get("status_code") else [200],
                }
            if isinstance(primary.get("request_payload_schema"), dict):
                step["required_inputs"] = sorted(primary["request_payload_schema"].keys())

        if kind == "payment_checkpoint":
            step["confirmation_evidence_rules"] = [
                "Manual operator review required before any irreversible payment."
            ]

        # Collapse consecutive duplicate/backtracked steps (e.g. operator retry or misclick recovery)
        if steps:
            prev = steps[-1]
            same_endpoint = prev.get("endpoint") and step.get("endpoint") and prev["endpoint"]["path_template"] == step["endpoint"]["path_template"]
            same_kind_and_name = prev["kind"] == step["kind"] and prev["name"] == step["name"]
            if same_endpoint or same_kind_and_name:
                prev["evidence_confidence"] = max(prev["evidence_confidence"], step["evidence_confidence"])
                if step.get("source_correlation_ids"):
                    merged_corrs = list(dict.fromkeys((prev.get("source_correlation_ids") or []) + step["source_correlation_ids"]))
                    prev["source_correlation_ids"] = merged_corrs
                transitions.append({
                    "from_step_id": prev["step_id"],
                    "to_step_id": prev["step_id"],
                    "condition": "retry_or_backtrack_recovery",
                })
                continue

            transitions.append({
                "from_step_id": prev["step_id"],
                "to_step_id": step_id,
                "condition": "previous_step_succeeded",
            })

        steps.append(step)

    if not steps:
        steps.append({
            "step_id": "step_01_navigation",
            "name": "Initial Portal Navigation",
            "kind": "navigation",
            "execution_mode": "automated_browser",
            "evidence_confidence": 0.5,
        })

    slug = re.sub(r"[^a-z0-9]+", "_", (pkg.get("session", {}).get("origin_host") or "portal").lower()).strip("_")

    return {
        "schema_version": "1.0.0",
        "workflow_id": f"wf_{slug}_{pkg['package_id']}",
        "version": "1.0.0",
        "name": f"Reconstructed Workflow ({pkg.get('session', {}).get('origin_host', 'portal')})",
        "description": "Draft domain-neutral workflow reconstructed from a sanitized DiscoveryPackage. Requires domain review before execution.",
        "source_package_ids": [pkg["package_id"]],
        "capabilities": {
            "supported_operations": sorted(supported_ops) if supported_ops else ["search_discovery"],
            "unsupported_operations": ["cancellation"],
            "requires_human_checkpoints": requires_human,
        },
        "steps": steps,
        "transitions": transitions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconstruct a WorkflowSpec and analysis report from a sanitized DiscoveryPackage.")
    parser.add_argument("package_path", type=Path, help="Path to *.discovery-package.json")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output WorkflowSpec JSON path")
    parser.add_argument("--report", type=Path, default=None, help="Optional Markdown Discovery Analysis Report output path")
    args = parser.parse_args()

    pkg = load_json(args.package_path)
    pkg_schema = load_json(DISCOVERY_SCHEMA_PATH)
    wf_schema = load_json(WORKFLOW_SCHEMA_PATH)

    Draft202012Validator(pkg_schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(pkg)
    workflow_spec = reconstruct_workflow(pkg)
    Draft202012Validator(wf_schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(workflow_spec)

    graph = run_analysis_pipeline(pkg, workflow_spec)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(render_markdown_report(pkg, workflow_spec, graph), encoding="utf-8")
        print(f"[OK] Wrote Discovery Analysis Report to {args.report}")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(workflow_spec, indent=2), encoding="utf-8")
        print(f"[OK] Wrote validated WorkflowSpec to {args.output}")
    elif not args.report:
        print(json.dumps(workflow_spec, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
