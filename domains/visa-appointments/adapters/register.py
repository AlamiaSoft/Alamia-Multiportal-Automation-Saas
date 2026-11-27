"""Domain Pack #1 registration hook (keeps core execution-engine domain-neutral)."""

from __future__ import annotations

from alamia_automation.registry.adapter_registry import AdapterRegistry

from .gvc.adapter import GVCAdapter
from .vfs.adapter import VFSAdapter


def register_visa_domain_adapters(registry: AdapterRegistry) -> None:
    registry.register("gvc", GVCAdapter)
    registry.register("vfs", VFSAdapter)
