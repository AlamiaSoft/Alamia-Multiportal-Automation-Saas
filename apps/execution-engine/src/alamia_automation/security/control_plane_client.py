"""Client for Alamia Laravel 13 Control Plane (Quota Gating, Lease Settlement, OTP Lock & Playbooks).

Enforces fail-closed booking quota authorization when configured:
  - ALAMIA_CONTROL_PLANE_URL=http://127.0.0.1:8000
  - ALAMIA_WORKER_API_TOKEN=alm_wk_...
    OR automatic token exchange via Control Plane API:
  - ALAMIA_OPERATOR_EMAIL=admin@alamia.io
  - ALAMIA_OPERATOR_PASSWORD=...
  - ALAMIA_TENANT_ID=kamal-express  (optional if account belongs to one tenant)
  - ALAMIA_WORKER_NAME=Operator Console
  - ALAMIA_QUOTA_ENFORCEMENT=strict  (default when URL + token/credentials are set)
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import threading
import time
from pathlib import Path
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
        operator_email: str | None = None,
        operator_password: str | None = None,
        tenant_id: str | None = None,
        worker_name: str | None = None,
        device_label: str | None = None,
        token_cache_path: Path | str | None = None,
        http_request: Callable[..., Any] | None = None,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._explicit_base_url = base_url
        self._explicit_token = worker_token
        self._explicit_enforcement = enforcement
        self._explicit_operator_email = operator_email
        self._explicit_operator_password = operator_password
        self._explicit_tenant_id = tenant_id
        self._explicit_worker_name = worker_name
        self._explicit_device_label = device_label
        self._explicit_cache_path = Path(token_cache_path) if token_cache_path is not None else None
        self._http_request = http_request or requests.request
        self._timeout = timeout_seconds
        self._token_lock = threading.Lock()
        self._fetched_token: str = ""
        self._fetched_signature: str = ""
        self._interactive_token: str = ""
        self._interactive_profile: dict[str, Any] = {}
        self._signed_out: bool = False
        self._revoked_notice: str = ""
        self._last_token_error: dict[str, str] | None = None
        self._cached_status: dict[str, Any] | None = None
        self._cached_at: float = 0.0

    @property
    def base_url(self) -> str:
        raw = self._explicit_base_url if self._explicit_base_url is not None else os.getenv("ALAMIA_CONTROL_PLANE_URL", "")
        return raw.strip().rstrip("/")

    @property
    def operator_email(self) -> str:
        raw = self._explicit_operator_email if self._explicit_operator_email is not None else os.getenv("ALAMIA_OPERATOR_EMAIL", "")
        return raw.strip()

    @property
    def operator_password(self) -> str:
        raw = self._explicit_operator_password if self._explicit_operator_password is not None else os.getenv("ALAMIA_OPERATOR_PASSWORD", "")
        return raw.strip()

    @property
    def tenant_id(self) -> str:
        raw = self._explicit_tenant_id if self._explicit_tenant_id is not None else os.getenv("ALAMIA_TENANT_ID", "")
        return raw.strip()

    @property
    def worker_name(self) -> str:
        raw = self._explicit_worker_name if self._explicit_worker_name is not None else os.getenv("ALAMIA_WORKER_NAME", "")
        return raw.strip() or "Operator Console"

    @property
    def device_label(self) -> str:
        raw = self._explicit_device_label if self._explicit_device_label is not None else os.getenv("ALAMIA_WORKER_DEVICE_LABEL", "")
        return raw.strip() or socket.gethostname()

    def _credential_signature(self) -> str:
        raw = f"{self.base_url}|{self.operator_email.lower()}|{self.tenant_id}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _default_cache_path(self) -> Path:
        if self._explicit_cache_path is not None:
            return self._explicit_cache_path
        env_cache = os.getenv("ALAMIA_WORKER_TOKEN_CACHE_PATH", "").strip()
        if env_cache:
            return Path(env_cache)
        queue_db = os.getenv("ALAMIA_QUEUE_DB_PATH", "").strip()
        if queue_db:
            return Path(queue_db).parent / "control_plane_worker_token.json"
        return Path(__file__).resolve().parents[3] / "data" / "control_plane_worker_token.json"

    def _has_static_token(self) -> bool:
        if self._explicit_token is not None:
            return bool(self._explicit_token.strip())
        env_tok = os.getenv("ALAMIA_WORKER_API_TOKEN", "").strip()
        return bool(env_tok) and env_tok != "REPLACE_WITH_WORKER_TOKEN"

    def _load_cached_token(self) -> str:
        if self._signed_out:
            return ""
        if self._interactive_token:
            return self._interactive_token
        sig = self._credential_signature()
        if self._fetched_token and self._fetched_signature == sig:
            return self._fetched_token
        cache_path = self._default_cache_path()
        try:
            if cache_path.exists():
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                tok = str(payload.get("token") or "").strip()
                if not tok:
                    return ""
                if payload.get("interactive") and payload.get("base_url") == self.base_url:
                    self._interactive_token = tok
                    self._interactive_profile = {
                        "user_id": payload.get("user_id"),
                        "user_name": payload.get("user_name") or "",
                        "user_email": payload.get("user_email") or "",
                        "tenant_id": payload.get("tenant_id") or "",
                        "tenant_name": payload.get("tenant_name") or "",
                        "worker_id": payload.get("worker_id"),
                    }
                    return tok
                if payload.get("signature") == sig:
                    self._fetched_token = tok
                    self._fetched_signature = sig
                    return tok
        except Exception:
            pass
        return ""

    def _save_cached_token(
        self,
        token: str,
        *,
        interactive: bool = False,
        profile: dict[str, Any] | None = None,
    ) -> None:
        sig = self._credential_signature()
        self._signed_out = False
        self._revoked_notice = ""
        if interactive:
            self._interactive_token = token
            self._interactive_profile = dict(profile or {})
        else:
            self._fetched_token = token
            self._fetched_signature = sig
        cache_path = self._default_cache_path()
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            data: dict[str, Any] = {
                "signature": sig,
                "base_url": self.base_url,
                "token": token,
                "tenant_id": (profile or {}).get("tenant_id") or self.tenant_id,
                "interactive": interactive,
            }
            if profile:
                data.update({
                    "user_id": profile.get("user_id"),
                    "user_name": profile.get("user_name") or "",
                    "user_email": profile.get("user_email") or "",
                    "tenant_name": profile.get("tenant_name") or "",
                    "worker_id": profile.get("worker_id"),
                })
            cache_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _clear_cached_token(self) -> None:
        self._fetched_token = ""
        self._fetched_signature = ""
        self._interactive_token = ""
        self._interactive_profile = {}
        cache_path = self._default_cache_path()
        try:
            if cache_path.exists():
                cache_path.unlink()
        except Exception:
            pass

    @property
    def worker_token(self) -> str:
        if self._signed_out:
            return ""
        if self._explicit_token is not None:
            tok = self._explicit_token.strip()
            if tok:
                return tok
            return self._load_cached_token()
        interactive_or_cached = self._load_cached_token()
        if interactive_or_cached and self._interactive_token:
            return interactive_or_cached
        env_tok = os.getenv("ALAMIA_WORKER_API_TOKEN", "").strip()
        if env_tok and env_tok != "REPLACE_WITH_WORKER_TOKEN":
            return env_tok
        return interactive_or_cached

    def has_operator_credentials(self) -> bool:
        return bool(self.operator_email and self.operator_password)

    def sign_in(
        self,
        email: str,
        password: str,
        *,
        tenant_id: str = "",
        worker_name: str = "",
    ) -> tuple[bool, str, dict[str, Any]]:
        """Authenticate an operator interactively via Control Plane POST /api/v1/workers/token."""
        if not self.base_url:
            return False, "ALAMIA_CONTROL_PLANE_URL is not configured.", {"error_code": "NOT_CONFIGURED"}
        payload: dict[str, Any] = {
            "email": email.strip(),
            "password": password,
            "worker_name": worker_name.strip() or self.worker_name,
            "device_label": self.device_label,
        }
        effective_tenant = tenant_id.strip() or self.tenant_id
        if effective_tenant:
            payload["tenant_id"] = effective_tenant

        try:
            resp = self._http_request(
                "POST",
                f"{self.base_url}/api/v1/workers/token",
                json=payload,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=self._timeout,
            )
            status_code = int(getattr(resp, "status_code", 0))
            body = resp.json() if hasattr(resp, "json") else {}
            token = str((body or {}).get("token") or "").strip()
            if status_code in (200, 201) and isinstance(body, dict) and body.get("ok") and token:
                profile = {
                    "user_id": body.get("user_id"),
                    "user_name": body.get("user_name") or email.strip(),
                    "user_email": body.get("user_email") or email.strip(),
                    "tenant_id": body.get("tenant_id") or effective_tenant,
                    "tenant_name": body.get("tenant_name") or "",
                    "worker_id": body.get("worker_id"),
                }
                self._save_cached_token(token, interactive=True, profile=profile)
                self._last_token_error = None
                self._cached_at = 0.0
                return True, "", body
            err_code = str((body or {}).get("error_code") or f"HTTP_{status_code}")
            err_msg = str((body or {}).get("message") or f"Authentication failed (HTTP {status_code}).")
            return False, err_msg, {
                "error_code": err_code,
                "http_status": status_code,
                "tenants": (body or {}).get("tenants") or [],
            }
        except Exception as exc:
            return False, f"Control Plane unreachable: {exc}", {"error_code": "CONTROL_PLANE_UNREACHABLE", "http_status": 503}

    def sign_out(self) -> None:
        with self._token_lock:
            tok = self.worker_token
            if tok and self.base_url:
                try:
                    self._http_request(
                        "POST",
                        f"{self.base_url}/api/v1/workers/revoke-current",
                        headers={"Accept": "application/json", "Authorization": f"Bearer {tok}"},
                        timeout=3.0,
                    )
                except Exception:
                    pass
            self._clear_cached_token()
            self._signed_out = True
            self._cached_status = None
            self._cached_at = 0.0

    def session_info(self) -> dict[str, Any]:
        configured = self.is_configured()
        if not configured:
            return {"configured": False, "auth_required": False, "signed_in": False}
        tok = self.worker_token
        if not tok:
            if not self._signed_out and self.has_operator_credentials():
                self.acquire_worker_token()
                tok = self.worker_token
        signed_in = bool(tok)
        st = self._cached_status or {}
        profile = self._interactive_profile or {}
        return {
            "configured": True,
            "auth_required": not signed_in,
            "signed_in": signed_in,
            "revoked_notice": self._revoked_notice,
            "user_name": st.get("user_name") or profile.get("user_name") or "",
            "user_email": st.get("user_email") or profile.get("user_email") or "",
            "tenant_id": st.get("tenant_id") or profile.get("tenant_id") or self.tenant_id,
            "tenant_name": st.get("tenant_name") or profile.get("tenant_name") or "",
            "worker_id": st.get("worker_id") or profile.get("worker_id"),
        }

    def acquire_worker_token(self, *, force: bool = False) -> tuple[bool, str]:
        """Exchange ALAMIA_OPERATOR_EMAIL/PASSWORD with Control Plane /api/v1/workers/token when static token is unset."""
        if not self.is_configured():
            return False, "Control Plane is not configured."
        if self._has_static_token():
            return True, ""
        with self._token_lock:
            existing = self._load_cached_token()
            if existing and not force:
                return True, ""
            if not self.has_operator_credentials():
                self._last_token_error = {
                    "error_code": "MISSING_WORKER_TOKEN",
                    "error": "Set ALAMIA_WORKER_API_TOKEN or ALAMIA_OPERATOR_EMAIL + ALAMIA_OPERATOR_PASSWORD.",
                }
                return False, self._last_token_error["error"]

            payload: dict[str, Any] = {
                "email": self.operator_email,
                "password": self.operator_password,
                "worker_name": self.worker_name,
                "device_label": self.device_label,
            }
            if self.tenant_id:
                payload["tenant_id"] = self.tenant_id

            try:
                resp = self._http_request(
                    "POST",
                    f"{self.base_url}/api/v1/workers/token",
                    json=payload,
                    headers={"Accept": "application/json", "Content-Type": "application/json"},
                    timeout=self._timeout,
                )
                status_code = int(getattr(resp, "status_code", 0))
                body = resp.json() if hasattr(resp, "json") else {}
                token = str((body or {}).get("token") or "").strip()
                if status_code in (200, 201) and isinstance(body, dict) and body.get("ok") and token:
                    self._save_cached_token(token)
                    self._last_token_error = None
                    self._cached_at = 0.0
                    return True, ""
                err_code = str((body or {}).get("error_code") or f"HTTP_{status_code}")
                err_msg = str((body or {}).get("message") or f"Token exchange failed (HTTP {status_code}).")
                self._last_token_error = {"error_code": err_code, "error": err_msg}
                return False, err_msg
            except Exception as exc:
                self._last_token_error = {
                    "error_code": "CONTROL_PLANE_UNREACHABLE",
                    "error": f"Control Plane unreachable during token exchange: {exc}",
                }
                return False, self._last_token_error["error"]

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

    def _ensure_token_or_error(self) -> dict[str, Any] | None:
        if self.worker_token:
            return None
        if not self._signed_out and self.has_operator_credentials():
            ok, err_msg = self.acquire_worker_token()
            if ok:
                return None
            err = self._last_token_error or {}
            err_code = err.get("error_code", "TOKEN_EXCHANGE_FAILED")
            return {
                "configured": True,
                "reachable": err_code != "CONTROL_PLANE_UNREACHABLE",
                "enforcement": self.enforcement,
                "error": err_msg or err.get("error") or "Worker token exchange failed.",
                "error_code": err_code,
                "quotas": [],
            }
        return {
            "configured": True,
            "auth_required": True,
            "reachable": True,
            "enforcement": self.enforcement,
            "error": "Staff sign-in required. Sign in with your Control Plane staff account.",
            "error_code": "STAFF_AUTH_REQUIRED",
            "quotas": [],
        }

    def get_license_status(self, *, force_refresh: bool = False) -> dict[str, Any]:
        if not self.is_configured():
            return {"configured": False, "enforcement": "off", "quotas": []}

        if not force_refresh and self._cached_status and (time.monotonic() - self._cached_at) < 5.0:
            return dict(self._cached_status)

        tok_err = self._ensure_token_or_error()
        if tok_err is not None:
            return tok_err

        try:
            resp = self._http_request(
                "GET",
                f"{self.base_url}/api/v1/license/status",
                headers=self._headers(),
                timeout=self._timeout,
            )
            status_code = int(getattr(resp, "status_code", 0))
            body = resp.json() if hasattr(resp, "json") else {}
            if (
                status_code == 401
                and isinstance(body, dict)
                and body.get("error_code") == "INVALID_WORKER_TOKEN"
                and not self._has_static_token()
                and self.has_operator_credentials()
            ):
                self._clear_cached_token()
                ok_retry, _ = self.acquire_worker_token(force=True)
                if ok_retry:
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
            err_code = str((body or {}).get("error_code") or f"HTTP_{status_code}")
            err_msg = str((body or {}).get("message") or f"HTTP {status_code}")
            lockout_notices = {
                "SESSION_FORCE_LOGGED_OUT": "Logged out by administrator. Sign in again to continue.",
                "WORKER_REVOKED": "Console session revoked by administrator (WORKER_REVOKED).",
                "STAFF_SUSPENDED": "Your staff login has been disabled by your agency administrator (STAFF_SUSPENDED).",
                "LICENSE_REVOKED": "Agency license is suspended or revoked (LICENSE_REVOKED). Contact Alamia Support.",
                "LICENSE_EXPIRED": "Agency license subscription has expired (LICENSE_EXPIRED). Renew plan to continue.",
                "TENANT_SUSPENDED": "Agency license is suspended (TENANT_SUSPENDED). Contact Alamia Support.",
                "INVALID_WORKER_TOKEN": "Session token expired or invalid. Please sign in again.",
            }
            if (
                status_code in (401, 403)
                and err_code in lockout_notices
                and bool(self._interactive_token)
                and not self._has_static_token()
            ):
                self._clear_cached_token()
                self._signed_out = True
                self._cached_status = None
                self._cached_at = 0.0
                self._revoked_notice = lockout_notices[err_code]
                return {
                    "configured": True,
                    "auth_required": True,
                    "remote_revoked": True,
                    "reachable": True,
                    "enforcement": self.enforcement,
                    "error": self._revoked_notice,
                    "error_code": err_code,
                    "quotas": [],
                }
            return {
                "configured": True,
                "reachable": True,
                "enforcement": self.enforcement,
                "error": err_msg,
                "error_code": err_code,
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
            if status.get("auth_required"):
                return (
                    False,
                    "Staff sign-in required. Sign in with your Control Plane staff account first.",
                    status,
                )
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

        tok_err = self._ensure_token_or_error()
        if tok_err is not None:
            return {
                "ok": False,
                "error_code": tok_err["error_code"],
                "message": tok_err["error"],
                "remaining_quota": 0,
            }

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

    def get_authorized_payment_card(self, route_code: str = "") -> dict[str, Any] | None:
        """Fetch an active, auto-pay authorized card for this tenant/route from Control Plane."""
        if not self.is_configured():
            return None
        try:
            params = {"route_code": route_code} if route_code else None
            resp = self._http_request(
                "GET",
                f"{self.base_url}/api/v1/payment-cards/authorized",
                params=params,
                headers=self._headers(),
                timeout=self._timeout,
            )
            if int(getattr(resp, "status_code", 0)) == 200:
                body = resp.json() if hasattr(resp, "json") else {}
                if isinstance(body, dict) and body.get("ok") and isinstance(body.get("card"), dict):
                    return body["card"]
        except Exception:
            pass
        return None
