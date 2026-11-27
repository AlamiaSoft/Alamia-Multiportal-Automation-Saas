"""Markdown report renderer for Discovery Studio Analyzer outputs."""

from __future__ import annotations

from graph import DiscoveryGraph


def render_markdown_report(pkg: dict, workflow_spec: dict, graph: DiscoveryGraph) -> str:
    session = pkg.get("session", {})
    redaction = pkg.get("redaction", {})
    endpoints = graph.get_nodes_by_type("Endpoint")
    variables = graph.get_nodes_by_type("Variable")
    states = graph.get_nodes_by_type("State")
    transitions = graph.get_edges(relationship="TRANSITION")

    lines: list[str] = [
        f"# Discovery Analysis Report — `{session.get('origin_host', 'unknown-host')}`",
        "",
        "## 1. Session & Redaction Summary",
        f"- **Package ID:** `{pkg.get('package_id')}`",
        f"- **Start URL:** `{session.get('start_url')}`",
        f"- **Capture Window:** `{session.get('started_at')}` → `{session.get('ended_at')}`",
        f"- **Redaction Status:** `{redaction.get('status')}` (Policy v`{redaction.get('policy_version')}`, `{redaction.get('redacted_fields_count')}` fields redacted)",
        f"- **Observed Counts:** `{len(pkg.get('actions', []))}` actions, `{len(pkg.get('network_events', []))}` network events, `{len(pkg.get('correlations', []))}` correlations",
        "",
        "## 2. Inferred Workflow State Graph",
    ]

    if transitions:
        for edge in transitions:
            src_name = graph.nodes[edge.source].properties.get("name", edge.source)
            dst_name = graph.nodes[edge.target].properties.get("name", edge.target)
            lines.append(f"- `{src_name}` → `{dst_name}` *(confidence: {edge.confidence:.2f})*")
    else:
        for st in states:
            lines.append(f"- `{st.properties.get('name', st.node_id)}`")

    lines.extend(["", "## 3. Auth, Cookie & CSRF Dependencies"])
    if variables:
        for var in variables:
            consumers = [e.source for e in graph.get_edges(target=var.node_id, relationship="CONSUMES_VARIABLE")]
            lines.append(
                f"- **`{var.node_id}`** (kind: `{var.properties.get('kind')}`, confidence: `{var.confidence:.2f}`) — consumed by {len(consumers)} endpoint(s): "
                + ", ".join(f"`{c}`" for c in consumers[:8])
            )
    else:
        lines.append("- *No auth, cookie, or CSRF dependencies observed in captured traffic.*")

    lines.extend([
        "",
        "## 4. Non-Static API Endpoint Inventory",
        "| Method | Path | Statuses | Auth/Session Deps | Request Keys | Response Keys |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])

    if endpoints:
        for ep in endpoints:
            deps = [e.target for e in graph.get_edges(source=ep.node_id, relationship="CONSUMES_VARIABLE")]
            req_edges = graph.get_edges(source=ep.node_id, relationship="HAS_REQUEST_SCHEMA")
            res_edges = graph.get_edges(source=ep.node_id, relationship="HAS_RESPONSE_SCHEMA")
            req_keys = graph.nodes[req_edges[0].target].properties.get("keys", []) if req_edges else []
            res_keys = graph.nodes[res_edges[0].target].properties.get("keys", []) if res_edges else []
            statuses = ", ".join(str(s) for s in ep.properties.get("status_codes", []))
            lines.append(
                f"| `{ep.properties.get('method')}` | `{ep.properties.get('path')}` | `{statuses}` | "
                f"{', '.join(f'`{d}`' for d in deps) or '—'} | "
                f"{', '.join(f'`{k}`' for k in req_keys[:6]) or '—'} | "
                f"{', '.join(f'`{k}`' for k in res_keys[:6]) or '—'} |"
            )
    else:
        lines.append("| — | *No non-static endpoints captured* | — | — | — | — |")

    lines.extend(["", "## 5. Reconstructed Workflow Steps (`WorkflowSpec`)"])
    for step in workflow_spec.get("steps", []):
        ep_info = ""
        if "endpoint" in step:
            ep_info = f" — `{step['endpoint']['method']} {step['endpoint']['path_template']}`"
        lines.append(
            f"- **`{step['step_id']}`** (`{step['kind']}`, mode: `{step['execution_mode']}`, confidence: `{step['evidence_confidence']}`): "
            f"{step['name']}{ep_info}"
        )

    return "\n".join(lines) + "\n"
