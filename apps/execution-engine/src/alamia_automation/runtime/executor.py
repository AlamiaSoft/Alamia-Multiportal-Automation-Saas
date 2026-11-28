"""Domain-neutral TaskExecutor orchestrating adapters via AdapterRegistry."""

from __future__ import annotations

import time
from typing import Any

from alamia_automation.capabilities.models import (
    AdapterError,
    OperationResult,
    PaymentCheckpointStopError,
    UnsupportedCapabilityError,
)
from alamia_automation.context.portal_context import AccountMaterial, PortalContext
from alamia_automation.registry.adapter_registry import AdapterRegistry


class TaskExecutor:
    """Executes validated ExecutionTasks through registered adapters with retry/recovery."""

    def __init__(self, registry: AdapterRegistry, otp_resolver: Any | None = None) -> None:
        self.registry = registry
        self.otp_resolver = otp_resolver

    def run(
        self,
        context: PortalContext,
        account: AccountMaterial,
        task: dict[str, Any],
        *,
        adapter_kwargs: dict[str, Any] | None = None,
    ) -> OperationResult:
        operation = task.get("operation", "monitor")
        max_retries = int(task.get("max_retries", 1))
        adapter = self.registry.create(
            context,
            otp_resolver=self.otp_resolver,
            **(adapter_kwargs or {}),
        )

        try:
            caps = adapter.capabilities()
            if operation == "monitor" and not caps.supports("availability_monitoring"):
                raise UnsupportedCapabilityError(context.adapter_key, "availability_monitoring")
            if operation == "execute" and not caps.supports("form_preparation"):
                raise UnsupportedCapabilityError(context.adapter_key, "form_preparation")

            adapter.initialize(account)

            for attempt in range(max_retries + 1):
                try:
                    if not adapter.authenticate():
                        raise AdapterError("ACCOUNT_INVALID", "Authentication returned False.", retryable=False)

                    if operation in ("monitor", "discover"):
                        return adapter.discover(task)

                    if operation == "prewarm":
                        prewarm_fn = getattr(adapter, "prewarm", None)
                        if not callable(prewarm_fn):
                            return OperationResult(
                                status="COMPLETED",
                                provider_code=context.provider_code,
                                route_code=context.route_code,
                                operation="prewarm",
                                data={"armed": False, "reason": "prewarm_not_supported"},
                            )
                        return prewarm_fn(task)

                    if operation == "execute":
                        result = adapter.execute(task)
                        if result.status == "COMPLETED" and not adapter.verify(task, result):
                            return OperationResult(
                                status="FAILED",
                                provider_code=context.provider_code,
                                route_code=context.route_code,
                                operation=operation,
                                error_code="CONFIRMATION_UNVERIFIED",
                                message="Execution completed without verifiable confirmation evidence.",
                            )
                        return result

                    raise UnsupportedCapabilityError(context.adapter_key, operation)

                except PaymentCheckpointStopError as stop_exc:
                    stop_data: dict[str, Any] = {"reference_number": stop_exc.reference_number}
                    if stop_exc.payment_url:
                        stop_data["payment_url"] = stop_exc.payment_url
                    if stop_exc.payment_payload:
                        stop_data["payment_payload"] = stop_exc.payment_payload
                    return OperationResult(
                        status="STOPPED_BEFORE_PAYMENT",
                        provider_code=context.provider_code,
                        route_code=context.route_code,
                        operation=operation,
                        data=stop_data,
                        error_code=stop_exc.error_code,
                        message=str(stop_exc),
                    )
                except AdapterError as err:
                    if err.retryable and attempt < max_retries:
                        time.sleep(0.05)
                        continue
                    return OperationResult(
                        status="ESCALATED_HITL" if err.error_code == "HITL_REQUIRED" else "FAILED",
                        provider_code=context.provider_code,
                        route_code=context.route_code,
                        operation=operation,
                        error_code=err.error_code,
                        message=str(err),
                    )
        finally:
            adapter.close()

        return OperationResult(
            status="FAILED",
            provider_code=context.provider_code,
            route_code=context.route_code,
            operation=operation,
            error_code="PORTAL_SCHEMA_DRIFT",
            message="Exhausted execution attempts.",
        )
