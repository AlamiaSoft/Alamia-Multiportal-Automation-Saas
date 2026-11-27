"""Unit tests for Discovery Studio graph, auth/dataflow analyzers, and report renderer."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from analyzers import is_static_or_noise, run_analysis_pipeline
from reconstruct import reconstruct_workflow
from report import render_markdown_report

FIXTURE_PATH = (
    Path(__file__).resolve().parents[4]
    / "packages"
    / "contracts"
    / "fixtures"
    / "discovery-package.valid.sample.json"
)


def run_tests() -> int:
    # 1. Static/noise filter check
    assert is_static_or_noise("https://cdn.example.test/app.bundle.js") is True
    assert is_static_or_noise("https://fonts.googleapis.com/css2?family=Inter") is True
    assert is_static_or_noise("https://portal.example.test/api/v1/availability/search") is False
    print("[PASS] Static asset & telemetry noise filter verified")

    # 2. Full pipeline on canonical sanitized fixture
    pkg = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    wf = reconstruct_workflow(pkg)
    graph = run_analysis_pipeline(pkg, wf)

    endpoints = {n.node_id for n in graph.get_nodes_by_type("Endpoint")}
    assert "POST /api/v1/auth/login" in endpoints
    assert "POST /api/v1/availability/search" in endpoints
    print(f"[PASS] EndpointAnalyzer cataloged {len(endpoints)} non-static endpoints")

    variables = {n.node_id for n in graph.get_nodes_by_type("Variable")}
    assert "Var:auth:authorization" in variables
    assert "Var:cookie:cookie" in variables
    print(f"[PASS] DataFlowReasoner extracted variables: {sorted(variables)}")

    states = {n.node_id for n in graph.get_nodes_by_type("State")}
    assert "State:Anonymous" in states
    assert "State:Authenticated" in states
    assert "State:HumanCheckpoint" in states
    assert "State:DiscoverySearch" in states
    print(f"[PASS] StateGraphReasoner inferred states: {sorted(states)}")

    md = render_markdown_report(pkg, wf, graph)
    assert "POST" in md and "/api/v1/availability/search" in md and "Var:auth:authorization" in md
    print("[PASS] Markdown Discovery Analysis Report rendered cleanly")

    print("\nALL ANALYZER TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
