"""Provenance-aware workflow knowledge graph for Discovery Studio Analyzer.

Domain-neutral graph model adapted from PortalMind prototypes to operate
exclusively on sanitized DiscoveryPackage artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GraphNode:
    node_type: str
    node_id: str
    properties: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    created_by: str = "analyzer"
    evidence: list[str] = field(default_factory=list)


@dataclass
class GraphEdge:
    source: str
    target: str
    relationship: str
    confidence: float = 1.0
    created_by: str = "analyzer"
    evidence: list[str] = field(default_factory=list)


class DiscoveryGraph:
    """In-memory directed graph of endpoints, auth dependencies, schemas, and states."""

    def __init__(self) -> None:
        self.nodes: dict[str, GraphNode] = {}
        self.edges: list[GraphEdge] = []
        self._edge_keys: set[tuple[str, str, str]] = set()

    def add_node(self, node: GraphNode) -> GraphNode:
        existing = self.nodes.get(node.node_id)
        if existing:
            existing.properties.update(node.properties)
            existing.confidence = max(existing.confidence, node.confidence)
            for ev in node.evidence:
                if ev not in existing.evidence:
                    existing.evidence.append(ev)
            return existing
        self.nodes[node.node_id] = node
        return node

    def add_edge(self, edge: GraphEdge) -> None:
        key = (edge.source, edge.target, edge.relationship)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        self.edges.append(edge)

    def get_nodes_by_type(self, node_type: str) -> list[GraphNode]:
        return [n for n in self.nodes.values() if n.node_type == node_type]

    def get_edges(self, *, source: str | None = None, target: str | None = None, relationship: str | None = None) -> list[GraphEdge]:
        out: list[GraphEdge] = []
        for edge in self.edges:
            if source is not None and edge.source != source:
                continue
            if target is not None and edge.target != target:
                continue
            if relationship is not None and edge.relationship != relationship:
                continue
            out.append(edge)
        return out
