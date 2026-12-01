"""Client for Alamia Laravel 13 Control Plane (Quota Gating, Lease Settlement, OTP Lock & Playbooks).

Enforces fail-closed booking quota authorization when configured:
  - ALAMIA_CONTROL_PLANE_URL=http://127.0.0.1:8000
  - ALAMIA_WORKER_API_TOKEN=alm_wk_...
  - ALAMIA_QUOTA_ENFORCEMENT=strict  (default when URL + token are set)
"""

from __future__ import annotations

import hashlib
import os
import time
from typing import Any, Callable

import requests


class ControlPlaneClient:
    """Thin, fail-closed HTTP client bridging the local Operator Console to apps/control-plane."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        worker_token: str | None = None,
        enforcement: str | None = None,
        http_request: Callable[..., Any] | None = None,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._explicit_base_url = base_url
        self._explicit_token = worker_token
        self._explicit_enforcement = enforcement
        self._http_request = http_request or requests.request
        self._timeout = timeout_seconds
        self._cached_status: dict[str, Any] | None = None
        self._cached_at: float = 0.0

    @property
    def base_url(self) -> str:
        raw = self._explicit_base_url if self._explicit_base_url is not None else os.getenv("ALAMIA_CONTROL_PLANE_URL", "")
        return raw.strip().rstrip("/")

    @property
    def worker_token(self) -> str:
        raw = self._explicit_token if self._explicit_token is not None else os.getenv("ALAMIA_WORKER_API_TOKEN", "")
        return raw.strip()

    @property
    def enforcement(self) -> str:
        raw = self._explicit_enforcement if self._explicit_enforcement is not None else os.getenv("ALAMIA_QUOTA_ENFORCEMENT", "")
        mode = raw.strip().lower()
        if mode in ("strict", "off"):
            return mode
        return "strict" if bool(self.base_url) else "off"

    def is_configured(self) -> bool:
        return bool(self.base_url) and self.enforcement != "off"

    def playbook_url(self, route_code: str) -> str:
        if not self.base_url:
            return ""
        return f"{self.base_url}/playbooks/{route_code}"

    def otp_poll_url(self) -> str:
        if not self.base_url:
            return ""
        return f"{self.base_url}/api/v1/otp/latest"

    def _headers(self) -> dict[str, str]:
        hdrs = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.worker_token:
            hdrs["Authorization"] = f"Bearer {self.worker_token}"
        return hdrs

    @staticmethod
    def applicant_fingerprint(applicant: dict[str, Any]) -> str:
        passport = str(applicant.get("passportnumber") or "").strip().upper()
        dob = str(applicant.get("dateofbirth") or "").strip()
        raw = f"{passport}|{dob}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest() if passport else ""

    def get_license_status(self, *, force_refresh: bool = False) -> dict[str, Any]:
        if not self.is_configured():
            return {"configured": False, "enforcement": "off", "quotas": []}

        if not force_refresh and self._cached_status and (time.monotonic() - self._cached_at) < 20.0:
            return dict(self._cached_status)

        try:
            resp = self._http_request(
                "GET",
                f"{self.base_url}/api/v1/license/status",
                headers=self._headers(),
                timeout=self._timeout,
            )
            status_code = int(getattr(resp, "status_code", 0))
            body = resp.json() if hasattr(resp, "json") else {}
            if status_code == 200 and isinstance(body, dict):
                out = {"configured": True, "reachable": True, "enforcement": self.enforcement, **body}
                self._cached_status = out
                self._cached_at = time.monotonic()
                return dict(out)
            return {
                "configured": True,
                "reachable": True,
                "enforcement": self.enforcement,
                "error": body.get("message") or f"HTTP {status_code}",
                "error_code": body.get("error_code") or f"HTTP_{status_code}",
                "quotas": [],
            }
        except Exception as exc:
            return {
                "configured": True,
                "reachable": False,
                "enforcement": self.enforcement,
                "error": f"Control Plane unreachable: {exc}",
                "error_code": "CONTROL_PLANE_UNREACHABLE",
                "quotas": [],
            }

    def check_intake_quota(
        self,
        route_code: str,
        active_client_count: int,
        adding_count: int = 1,
    ) -> tuple[bool, str, dict[str, Any]]:
        """Verify tenant has enough remaining quota on Control Plane before queueing new client files."""
        if not self.is_configured():
            return True, "", {}

        status = self.get_license_status(force_refresh=True)
        if not status.get("reachable") or status.get("error_code"):
            return (
                False,
                f"Cannot verify agency quota ({status.get('error_code', 'UNREACHABLE')}): {status.get('error', 'Control Plane unreachable')}.",
                status,
            )
        if not status.get("tenant_active", True) or not status.get("worker_active", True):
            return False, "Agency license or operator token is inactive/revoked.", status

        quota_entry = next(
            (q for q in (status.get("quotas") or []) if q.get("route_code") == route_code),
            None,
        )
        if not quota_entry or not quota_entry.get("enabled"):
            return (
                False,
                f"Country route '{route_code}' is not enabled in your agency quota on Alamia Control Plane.",
                status,
            )

        remaining = int(quota_entry.get("remaining", 0))
        needed = active_client_count + adding_count
        if needed > remaining:
            return (
                False,
                f"Quota exceeded for {route_code}: {remaining} booking(s) remaining on your license, "
                f"and adding {adding_count} client(s) would bring active queue to {needed}. Contact Alamia to top up quota.",
                quota_entry,
            )
        return True, "", quota_entry

    def authorize_booking(
        self,
        *,
        route_code: str,
        center_code: str = "",
        category_code: str = "",
        sub_category_code: str = "",
        idempotency_key: str = "",
        applicant_hash: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fail-closed pre-booking authorization reserving 1 quota slot."""
        if not self.is_configured():
            return {"ok": True, "bypassed": True, "lease_id": ""}

        payload = {
            "route_code": route_code,
            "center_code": center_code,
            "category_code": category_code,
            "sub_category_code": sub_category_code,
            "idempotency_key": idempotency_key,
            "applicant_hash": applicant_hash,
            "metadata": metadata or {},
        }
        try:
            resp = self._http_request(
                "POST",
                f"{self.base_url}/api/v1/bookings/authorize",
                json=payload,
                headers=self._headers(),
                timeout=self._timeout,
            )
            status_code = int(getattr(resp, "status_code", 0))
            body = resp.json() if hasattr(resp, "json") else {}
            self._cached_at = 0.0
            if status_code in (200, 201) and isinstance(body, dict) and body.get("ok"):
                return body
            return {
                "ok": False,
                "error_code": (body or {}).get("error_code") or f"HTTP_{status_code}",
                "message": (body or {}).get("message") or f"Booking authorization denied (HTTP {status_code}).",
                "remaining_quota": (body or {}).get("remaining_quota", 0),
            }
        except Exception as exc:
            return {
                "ok": False,
                "error_code": "CONTROL_PLANE_UNREACHABLE",
                "message": f"Fail-closed: could not authorize booking with Control Plane ({exc}).",
            }

    def report_booking(
        self,
        lease_id: str,
        status: str,
        *,
        portal_ref_no: str = "",
        message: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Report AWAITING_PAYMENT (RequestRefNo), BOOKED (payment success), or FAILED/NO_SLOTS."""
        if not self.is_configured() or not lease_id:
            return {"ok": True, "bypassed": True}

        payload = {
            "status": status,
            "portal_ref_no": portal_ref_no,
            "message": message[:500],
            "metadata": metadata or {},
        }
        try:
            resp = self._http_request(
                "POST",
                f"{self.base_url}/api/v1/bookings/{lease_id}/report",
                json=payload,
                headers=self._headers(),
                timeout=self._timeout,
            )
            self._cached_at = 0.0
            body = resp.json() if hasattr(resp, "json") else {}
            if int(getattr(resp, "status_code", 0)) == 200 and isinstance(body, dict):
                return body
            return {"ok": False, "error_code": (body or {}).get("error_code", "REPORT_FAILED"), "message": (body or {}).get("message", "")}
        except Exception as exc:
            return {"ok": False, "error_code": "CONTROL_PLANE_UNREACHABLE", "message": str(exc)}

    def acquire_otp_slot(
        self,
        recipient: str,
        route_code: str,
        *,
        lease_id: str = "",
        bypass_cooldown: bool = False,
    ) -> dict[str, Any]:
        if not self.is_configured() or not recipient:
            return {"acquired": True, "bypassed": True}
        try:
            resp = self._http_request(
                "POST",
                f"{self.base_url}/api/v1/otp/acquire-slot",
                json={
                    "recipient": recipient,
                    "route_code": route_code,
                    "lease_id": lease_id or None,
                    "bypass_cooldown": bypass_cooldown,
                },
                headers=self._headers(),
                timeout=self._timeout,
            )
            body = resp.json() if hasattr(resp, "json") else {}
            if isinstance(body, dict):
                return body
        except Exception:
            pass
        return {"acquired": True, "fallback": True}

    def release_otp_slot(
        self,
        recipient: str,
        *,
        lease_id: str = "",
        apply_cooldown: bool = True,
    ) -> dict[str, Any]:
        if not self.is_configured() or not recipient:
            return {"released": True, "bypassed": True}
        try:
            resp = self._http_request(
                "POST",
                f"{self.base_url}/api/v1/otp/release-slot",
                json={
                    "recipient": recipient,
                    "lease_id": lease_id or None,
                    "apply_cooldown": apply_cooldown,
                },
                headers=self._headers(),
                timeout=self._timeout,
            )
            body = resp.json() if hasattr(resp, "json") else {}
            if isinstance(body, dict):
                return body
        except Exception:
            pass
        return {"released": False}
