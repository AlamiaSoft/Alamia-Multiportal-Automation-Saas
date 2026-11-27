"""Domain-neutral AutomationAdapter abstract interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from alamia_automation.capabilities.models import (
    OperationResult,
    PortalCapabilities,
    UnsupportedCapabilityError,
)
from alamia_automation.context.portal_context import AccountMaterial, PortalContext


class AutomationAdapter(ABC):
    """Base contract implemented by all domain-pack portal adapters."""

    adapter_key: str = "base"

    def __init__(self, context: PortalContext, otp_resolver: Any | None = None) -> None:
        self.context = context
        self.otp_resolver = otp_resolver
        self._initialized = False

    @abstractmethod
    def capabilities(self) -> PortalCapabilities:
        """Declare supported and unsupported operations explicitly."""

    def initialize(self, account: AccountMaterial) -> None:
        """Bind lease-scoped account/proxy material without mutating global state."""
        self.account = account
        self._initialized = True

    @abstractmethod
    def authenticate(self) -> bool:
        """Establish an authenticated portal session."""

    @abstractmethod
    def discover(self, task: dict[str, Any]) -> OperationResult:
        """Check availability or discover target options (monitoring phase)."""

    def execute(self, task: dict[str, Any]) -> OperationResult:
        """Execute a permitted workflow (form preparation / OTP / reservation)."""
        raise UnsupportedCapabilityError(self.adapter_key, "execute")

    def verify(self, task: dict[str, Any], result: OperationResult) -> bool:
        """Verify confirmation evidence before declaring execution success."""
        return bool(result.evidence)

    def close(self) -> None:
        """Release HTTP/browser session resources cleanly."""
        self._initialized = False
