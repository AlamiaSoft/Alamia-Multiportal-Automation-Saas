"""Modular domain-neutral analyzers & reasoners for sanitized DiscoveryPackages.

Adapted from PortalMind analyzer/reasoner prototypes:
- EndpointAnalyzer: filters static asset noise and catalogs unique API endpoints.
- AuthDependencyAnalyzer: detects Authorization/Bearer/Cookie/CSRF dependencies
  from redacted header presence (never touches raw secret values).
- DataFlowReasoner: lifts auth/session/CSRF headers into typed Variable dependencies.
- StateGraphReasoner: infers high-level workflow state transitions with provenance.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from graph import DiscoveryGraph, GraphEdge, GraphNode

PATH_SESSION_RE = re.compile(r"/\(S\([^)]+\)\)/", flags=re.IGNORECASE)


def normalize_endpoint_path(path: str) -> str:
    cleaned = path or "/"
    return PATH_SESSION_RE.sub("/(S({session}))/", cleaned)

STATIC_ASSET_SUFFIXES = (
    ".js", ".mjs", ".css", ".png", ".jpg", ".jpeg", ".gif", ".svg",
    ".ico", ".woff", ".woff2", ".ttf", ".eot", ".map", ".webp"
)

NOISE_HOST_SUBSTRINGS = (
    "google-analytics.com",
    "googletagmanager.com",
    "doubleclick.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "clarity.ms",
    "hotjar.com",
    "sentry.io",
)


def is_static_or_noise(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").lower()
    if any(noise in host for noise in NOISE_HOST_SUBSTRINGS):
        return True
    if path.endswith(STATIC_ASSET_SUFFIXES):
        return True
    return False


class EndpointAnalyzer:
    """Catalogs non-static HTTP endpoints and attaches request/response payload schemas."""

    def analyze(self, pkg: dict, graph: DiscoveryGraph) -> None:
        for evt in pkg.get("network_events", []):
            url = evt.get("url", "")
            if not url or is_static_or_noise(url):
                continue

            parsed = urlparse(url)
            method = evt.get("method", "GET").upper()
            path = normalize_endpoint_path(parsed.path or "/")
            endpoint_id = f"{method} {path}"
            req_id = evt.get("request_id", "")

            node = graph.add_node(
                GraphNode(
                    node_type="Endpoint",
                    node_id=endpoint_id,
                    properties={
                        "method": method,
                        "host": parsed.netloc,
                        "path": path,
                        "resource_type": evt.get("resource_type", "other"),
                        "status_codes": sorted(
                            set(
                                (graph.nodes[endpoint_id].properties.get("status_codes", []) if endpoint_id in graph.nodes else [])
                                + [evt.get("status_code", 0)]
                            )
                        ),
                    },
                    confidence=0.95,
                    created_by="EndpointAnalyzer",
                    evidence=[req_id] if req_id else [],
                )
            )

            req_schema = evt.get("request_payload_schema")
            if isinstance(req_schema, dict) and req_schema:
                schema_id = f"ReqSchema:{endpoint_id}"
                graph.add_node(
                    GraphNode(
                        node_type="Schema",
                        node_id=schema_id,
                        properties={"direction": "request", "schema": req_schema, "keys": sorted(req_schema.keys())},
                        confidence=0.9,
                        created_by="EndpointAnalyzer",
                        evidence=[req_id] if req_id else [],
                    )
                )
                graph.add_edge(GraphEdge(node.node_id, schema_id, "HAS_REQUEST_SCHEMA", 0.9, "EndpointAnalyzer", [req_id]))

            res_schema = evt.get("response_payload_schema")
            if isinstance(res_schema, dict) and res_schema:
                schema_id = f"ResSchema:{endpoint_id}"
                graph.add_node(
                    GraphNode(
                        node_type="Schema",
                        node_id=schema_id,
                        properties={"direction": "response", "schema": res_schema, "keys": sorted(res_schema.keys())},
                        confidence=0.9,
                        created_by="EndpointAnalyzer",
                        evidence=[req_id] if req_id else [],
                    )
                )
                graph.add_edge(GraphEdge(node.node_id, schema_id, "HAS_RESPONSE_SCHEMA", 0.9, "EndpointAnalyzer", [req_id]))


class AuthDependencyAnalyzer:
    """Detects auth, cookie, and CSRF header dependencies using redacted header names only."""

    def analyze(self, pkg: dict, graph: DiscoveryGraph) -> None:
        for evt in pkg.get("network_events", []):
            url = evt.get("url", "")
            if not url or is_static_or_noise(url):
                continue

            parsed = urlparse(url)
            endpoint_id = f"{evt.get('method', 'GET').upper()} {normalize_endpoint_path(parsed.path or '/')}"
            if endpoint_id not in graph.nodes:
                continue

            req_id = evt.get("request_id", "")
            req_headers = {k.lower(): v for k, v in (evt.get("request_headers") or {}).items()}
            res_headers = {k.lower(): v for k, v in (evt.get("response_headers") or {}).items()}

            for auth_hdr in ("authorization", "authorize", "x-auth-token"):
                if auth_hdr in req_headers:
                    auth_id = f"AuthHeader:{auth_hdr}"
                    graph.add_node(GraphNode("AuthToken", auth_id, {"type": "header", "name": auth_hdr}, 0.95, "AuthDependencyAnalyzer", [req_id]))
                    graph.add_edge(GraphEdge(endpoint_id, auth_id, "USES_AUTH", 0.95, "AuthDependencyAnalyzer", [req_id]))

            if "cookie" in req_headers:
                cookie_id = "Cookie:session"
                graph.add_node(GraphNode("Cookie", cookie_id, {"type": "cookie", "name": "cookie"}, 0.9, "AuthDependencyAnalyzer", [req_id]))
                graph.add_edge(GraphEdge(endpoint_id, cookie_id, "USES_COOKIE", 0.9, "AuthDependencyAnalyzer", [req_id]))

            if "set-cookie" in res_headers:
                cookie_id = "Cookie:session"
                graph.add_node(GraphNode("Cookie", cookie_id, {"type": "cookie", "name": "cookie"}, 0.9, "AuthDependencyAnalyzer", [req_id]))
                graph.add_edge(GraphEdge(endpoint_id, cookie_id, "SETS_COOKIE", 0.9, "AuthDependencyAnalyzer", [req_id]))

            for csrf_hdr in ("x-csrf-token", "x-xsrf-token"):
                if csrf_hdr in req_headers:
                    csrf_id = f"CsrfHeader:{csrf_hdr}"
                    graph.add_node(GraphNode("CsrfToken", csrf_id, {"type": "csrf", "name": csrf_hdr}, 0.92, "AuthDependencyAnalyzer", [req_id]))
                    graph.add_edge(GraphEdge(endpoint_id, csrf_id, "USES_CSRF", 0.92, "AuthDependencyAnalyzer", [req_id]))


class DataFlowReasoner:
    """Lifts AuthToken, Cookie, and CsrfToken nodes into Variable dependency nodes."""

    def reason(self, graph: DiscoveryGraph) -> None:
        mappings = [
            ("AuthToken", "USES_AUTH", "auth", 0.94),
            ("Cookie", "USES_COOKIE", "cookie", 0.90),
            ("CsrfToken", "USES_CSRF", "csrf", 0.92),
        ]
        for node_type, rel, var_kind, conf in mappings:
            for item in graph.get_nodes_by_type(node_type):
                var_id = f"Var:{var_kind}:{item.properties.get('name', item.node_id)}"
                graph.add_node(
                    GraphNode(
                        node_type="Variable",
                        node_id=var_id,
                        properties={"kind": var_kind, "name": item.properties.get("name", item.node_id)},
                        confidence=conf,
                        created_by="DataFlowReasoner",
                        evidence=list(item.evidence),
                    )
                )
                for edge in graph.get_edges(target=item.node_id, relationship=rel):
                    graph.add_edge(
                        GraphEdge(
                            source=edge.source,
                            target=var_id,
                            relationship="CONSUMES_VARIABLE",
                            confidence=conf,
                            created_by="DataFlowReasoner",
                            evidence=list(edge.evidence),
                        )
                    )


class StateGraphReasoner:
    """Infers coarse browser workflow states from variables and reconstructed steps."""

    def reason(self, workflow_spec: dict, graph: DiscoveryGraph) -> None:
        graph.add_node(GraphNode("State", "State:Anonymous", {"name": "Anonymous"}, 1.0, "StateGraphReasoner"))

        prev_state = "State:Anonymous"
        auth_vars = [v for v in graph.get_nodes_by_type("Variable") if v.properties.get("kind") == "auth"]
        step_kinds = {s.get("kind") for s in workflow_spec.get("steps", [])}

        if auth_vars or "authentication" in step_kinds:
            graph.add_node(
                GraphNode(
                    "State",
                    "State:Authenticated",
                    {"name": "Authenticated"},
                    0.9 if auth_vars else 0.75,
                    "StateGraphReasoner",
                    evidence=[v.node_id for v in auth_vars],
                )
            )
            graph.add_edge(GraphEdge(prev_state, "State:Authenticated", "TRANSITION", 0.85, "StateGraphReasoner"))
            prev_state = "State:Authenticated"

        if "otp_verification" in step_kinds or "human_intervention" in step_kinds:
            graph.add_node(GraphNode("State", "State:HumanCheckpoint", {"name": "Human Checkpoint (OTP/CAPTCHA)"}, 0.95, "StateGraphReasoner"))
            graph.add_edge(GraphEdge(prev_state, "State:HumanCheckpoint", "TRANSITION", 0.9, "StateGraphReasoner"))
            prev_state = "State:HumanCheckpoint"

        if "data_extraction" in step_kinds:
            graph.add_node(GraphNode("State", "State:DiscoverySearch", {"name": "Availability / Data Query"}, 0.88, "StateGraphReasoner"))
            graph.add_edge(GraphEdge(prev_state, "State:DiscoverySearch", "TRANSITION", 0.85, "StateGraphReasoner"))
            prev_state = "State:DiscoverySearch"

        if "payment_checkpoint" in step_kinds:
            graph.add_node(GraphNode("State", "State:PaymentStop", {"name": "Payment Checkpoint (Manual Stop)"}, 1.0, "StateGraphReasoner"))
            graph.add_edge(GraphEdge(prev_state, "State:PaymentStop", "TRANSITION", 1.0, "StateGraphReasoner"))


def run_analysis_pipeline(pkg: dict, workflow_spec: dict) -> DiscoveryGraph:
    graph = DiscoveryGraph()
    EndpointAnalyzer().analyze(pkg, graph)
    AuthDependencyAnalyzer().analyze(pkg, graph)
    DataFlowReasoner().reason(graph)
    StateGraphReasoner().reason(workflow_spec, graph)
    return graph
