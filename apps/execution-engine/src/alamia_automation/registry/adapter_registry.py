"""Deterministic, thread-safe AdapterRegistry for multi-domain execution."""

from __future__ import annotations

import threading
from typing import Any, Type

from alamia_automation.adapters.base import AutomationAdapter
from alamia_automation.capabilities.models import UnknownAdapterError
from alamia_automation.context.portal_context import PortalContext


class AdapterRegistry:
    """Maps adapter_key strings to AutomationAdapter subclasses."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._adapters: dict[str, Type[AutomationAdapter]] = {}

    def register(self, adapter_key: str, adapter_cls: Type[AutomationAdapter]) -> None:
        key = adapter_key.strip().lower()
        if not key:
            raise ValueError("adapter_key must be a non-empty string.")
        with self._lock:
            self._adapters[key] = adapter_cls

    def is_registered(self, adapter_key: str) -> bool:
        with self._lock:
            return adapter_key.strip().lower() in self._adapters

    def list_registered(self) -> list[str]:
        with self._lock:
            return sorted(self._adapters.keys())

    def create(
        self,
        context: PortalContext,
        *,
        otp_resolver: Any | None = None,
        **kwargs: Any,
    ) -> AutomationAdapter:
        key = context.adapter_key.strip().lower()
        with self._lock:
            adapter_cls = self._adapters.get(key)
        if adapter_cls is None:
            raise UnknownAdapterError(context.adapter_key)
        return adapter_cls(context=context, otp_resolver=otp_resolver, **kwargs)
