"""GVC World Adapter — Registered baseline adapter for GVC Greece (gvc-pk-gr).

Preserves proven GVC monitoring day-rules, Bearer auth, and 3-step booking
semantics behind the generic AutomationAdapter interface.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from alamia_automation.adapters.base import AutomationAdapter
from alamia_automation.capabilities.models import (
    AdapterError,
    OperationResult,
    PortalCapabilities,
)
from alamia_automation.context.portal_context import AccountMaterial, PortalContext


def weekday_for_date(date_str: str) -> str:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(date_str.strip(), fmt).strftime("%a")
        except ValueError:
            continue
    return ""


class GVCAdapter(AutomationAdapter):
    adapter_key = "gvc"

    def __init__(
        self,
        context: PortalContext,
        otp_resolver: Any | None = None,
        http_client: Any | None = None,
    ) -> None:
        super().__init__(context=context, otp_resolver=otp_resolver)
        self._http = http_client
        self._bearer_token: str | None = None

    def capabilities(self) -> PortalCapabilities:
        return PortalCapabilities(
            supported_operations=frozenset([
                "availability_monitoring",
                "search_discovery",
                "form_preparation",
                "form_submission",
                "otp_assisted_verification",
                "confirmation_verification",
            ]),
            unsupported_operations=frozenset(["cancellation"]),
            supports_otp_auto_retrieval=self.context.otp_policy.enabled,
            requires_human_payment_stop=False,
        )

    def initialize(self, account: AccountMaterial) -> None:
        super().initialize(account)
        if self._http is None:
            try:
                from curl_cffi import requests as c_requests
                self._http = c_requests.Session(impersonate="chrome120")
            except ImportError:
                import requests
                self._http = requests.Session()
            if account.proxy_string:
                self._http.proxies = {"http": account.proxy_string, "https": account.proxy_string}

    @property
    def _api_base(self) -> str:
        return (self.context.api_base_url or self.context.base_url).rstrip("/")

    def _headers(self) -> dict[str, str]:
        hdrs = {"Accept": "application/json, text/plain, */*", "Content-Type": "application/json"}
        if self._bearer_token:
            hdrs["Authorization"] = f"Bearer {self._bearer_token}"
        return hdrs

    def authenticate(self) -> bool:
        res = self._http.post(
            f"{self._api_base}/api/v1/auth/login",
            json={"username": self.account.username, "password": self.account.password},
            headers=self._headers(),
            timeout=30,
        )
        status = int(getattr(res, "status_code", 0))
        if status == 407:
            raise AdapterError("PROXY_AUTH_407", "Proxy authentication required (407).", retryable=True)
        if status == 403:
            raise AdapterError("WAF_CHALLENGE", "Imperva WAF challenge (403).", retryable=True)
        if status != 200:
            raise AdapterError("ACCOUNT_INVALID", f"GVC login failed (status={status}).", retryable=False)
        body = res.json()
        self._bearer_token = body.get("token") or body.get("accessToken")
        return True

    def discover(self, task: dict[str, Any]) -> OperationResult:
        day_rules = self.context.pacing_policy.active_days_by_service
        findings: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []

        for target in task.get("service_targets") or []:
            vac_id = str(target.get("location_code", "138"))
            app_type = str(target.get("category_code", self.context.route_config.get("default_appointment_type", "26")))
            date_from = str(target.get("date_from", ""))

            allowed = day_rules.get(app_type)
            if allowed is not None:
                wd = weekday_for_date(date_from)
                if not allowed or (wd and wd not in allowed):
                    skipped.append({"vac_id": vac_id, "app_type": app_type, "date": date_from, "reason": "inactive_weekday"})
                    continue

            res = self._http.put(
                f"{self._api_base}/api/v1/periodslot/slots",
                json={"datefrom": date_from, "type": int(app_type), "vac": {"id": int(vac_id)}},
                headers=self._headers(),
                timeout=15,
            )
            body = res.json() if int(getattr(res, "status_code", 0)) == 200 else {}
            ret = body.get("returnobject")
            raw_slots = ret.get("slots", []) if isinstance(ret, dict) else (ret if isinstance(ret, list) else [])
            available = [s for s in raw_slots if s.get("isavailable") and s.get("isselectable")]
            findings.append({"vac_id": vac_id, "app_type": app_type, "date": date_from, "available_count": len(available)})

        return OperationResult(
            status="COMPLETED",
            provider_code=self.context.provider_code,
            route_code=self.context.route_code,
            operation="monitor",
            data={"findings": findings, "skipped": skipped},
            evidence={"checked_targets": len(findings), "skipped_targets": len(skipped)},
        )

    def close(self) -> None:
        self._bearer_token = None
        super().close()
