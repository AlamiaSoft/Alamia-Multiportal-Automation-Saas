"""Structured capabilities, execution results, and provider-aware error taxonomy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class AdapterError(Exception):
    """Base error with standardized WorkerContract error_code classification."""

    def __init__(self, error_code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.retryable = retryable


class UnknownAdapterError(AdapterError):
    def __init__(self, adapter_key: str) -> None:
        super().__init__("UNSUPPORTED_CAPABILITY", f"No adapter registered for key '{adapter_key}'.", retryable=False)


class UnsupportedCapabilityError(AdapterError):
    def __init__(self, adapter_key: str, operation: str) -> None:
        super().__init__(
            "UNSUPPORTED_CAPABILITY",
            f"Adapter '{adapter_key}' does not support operation '{operation}'.",
            retryable=False,
        )


class ConsentRequiredError(AdapterError):
    def __init__(self, message: str = "Explicit user consent is required for automated OTP retrieval.") -> None:
        super().__init__("HITL_REQUIRED", message, retryable=False)


class OtpRetrievalTimeoutError(AdapterError):
    def __init__(self, message: str = "Timed out waiting for OTP verification code.") -> None:
        super().__init__("OTP_TIMEOUT", message, retryable=True)


class PaymentCheckpointStopError(AdapterError):
    """Raised intentionally when workflow reaches an irreversible payment checkpoint."""

    def __init__(
        self,
        reference_number: str | None = None,
        *,
        payment_url: str | None = None,
        payment_payload: dict[str, Any] | None = None,
    ) -> None:
        msg = f"Stopped cleanly before payment checkpoint (ref={reference_number or 'pending'})."
        super().__init__("HITL_REQUIRED", msg, retryable=False)
        self.reference_number = reference_number
        self.payment_url = payment_url
        self.payment_payload = dict(payment_payload or {})


@dataclass(frozen=True)
class PortalCapabilities:
    supported_operations: frozenset[str]
    unsupported_operations: frozenset[str] = frozenset()
    supports_otp_auto_retrieval: bool = False
    requires_human_payment_stop: bool = True

    def supports(self, operation: str) -> bool:
        return operation in self.supported_operations


@dataclass
class OperationResult:
    status: str  # COMPLETED | FAILED | ESCALATED_HITL | STOPPED_BEFORE_PAYMENT
    provider_code: str
    route_code: str
    operation: str
    data: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    message: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)
