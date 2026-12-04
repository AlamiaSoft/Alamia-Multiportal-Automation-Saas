"""Staff-Facing Alamia Operator Console (FastAPI).

Combines:
- Persistent SQLite client queue (CSV/JSON import -> survives restarts)
- Client-driven deduplicated Smart Poller with randomized jitter & 401 session pause
- Audible + desktop + optional webhook/Twilio operator alerting
- One-click manual Monitor / Assisted Booking via LiveBrowserSession (Chrome CDP 9222)
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[5]
for extra_path in (
    REPO_ROOT / "apps" / "execution-engine" / "src",
    REPO_ROOT / "packages" / "sdk-python" / "src",
    REPO_ROOT / "domains" / "visa-appointments",
):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from alamia_contracts import validate_contract
from alamia_automation.alerts.notifier import AlertDispatcher
from alamia_automation.browser.catalog_sync import sync_vfs_route_catalog
from alamia_automation.browser.session_boot import LiveBrowserSession
from alamia_automation.browser.vfs_ui_booker import VFSUiBooker, resolve_appointment_path
from alamia_automation.capabilities.models import AdapterError
from alamia_automation.cli.client_loader import load_clients
from alamia_automation.cli.run_portal import load_local_env
from alamia_automation.context.portal_context import AccountMaterial, PortalContext
from alamia_automation.queue.account_store import AccountPoolStore, VALID_ROLES
from alamia_automation.queue.client_store import ClientQueueStore, VALID_STATUSES
from alamia_automation.registry.adapter_registry import AdapterRegistry
from alamia_automation.runtime.booking_orchestrator import BookingOrchestrator
from alamia_automation.runtime.circuit_breaker import PortalCircuitBreaker
from alamia_automation.runtime.executor import TaskExecutor
from alamia_automation.runtime.smart_poller import SmartPoller
from alamia_automation.security.control_plane_client import ControlPlaneClient
from alamia_automation.security.otp_provider import (
    CompositeOtpResolver,
    ManualHitlOtpProvider,
    WebhookOtpProvider,
)
from alamia_automation.security.webhook_otp_client import build_webhook_otp_fetcher
from adapters.register import register_visa_domain_adapters

load_local_env(REPO_ROOT / "apps" / "execution-engine" / ".env")

STATIC_DIR = Path(__file__).resolve().parent / "static"
ROUTES_GLOB_ROOT = REPO_ROOT / "domains"
DEFAULT_DB_PATH = Path(
    os.getenv("ALAMIA_QUEUE_DB_PATH")
    or str(REPO_ROOT / "apps" / "execution-engine" / "data" / "operator_queue.db")
)

SAMPLE_CSV_HEADER = (
    "firstname,surname,dateofbirth,gender,nationality,passportnumber,passport_expiry,"
    "email,phone_prefix,phone_number,route_code,location_code,category_code,sub_category_code,date_from,date_to,priority"
)

SAMPLE_CSV_ROWS_BY_ROUTE: dict[str, list[str]] = {
    "vfs-pk-jp": [
        "ALI,KHAN,1992-05-14,M,PK,AB1234567,2032-05-14,client1@example.test,+92,3001234567,"
        "vfs-pk-jp,JPIA,SHORT_STAY,Short Stay - Business,2026-12-01,2026-12-31,10",
        "HINA,TARIQ,1994-03-10,F,PK,CD9876543,2033-03-10,client2@example.test,+92,3009876543,"
        "vfs-pk-jp,JPIA,JAPD,Long Term Stay with Certificate of Eligibility,2026-12-01,2026-12-31,20",
    ],
    "vfs-pk-nl": [
        "SARA,AHMED,1995-08-22,F,PK,EF7654321,2033-08-22,client3@example.test,+92,3007654321,"
        "vfs-pk-nl,NISL,Default_Netherlands_Pakistan,TR,2026-12-01,2026-12-31,20",
    ],
    "vfs-pk-hu": [
        "BILAL,RAZA,1996-11-05,M,PK,GH4567890,2032-11-05,client4@example.test,+92,3014567890,"
        "vfs-pk-hu,LHE,CVI,STU,2026-12-01,2026-12-31,20",
    ],
    "vfs-pk-at": [
        "AMNA,MALIK,1991-07-19,F,PK,JK2345678,2031-07-19,client5@example.test,+92,3022345678,"
        "vfs-pk-at,AUTVACKHI,Default_Austria_Pakistan,Visa,2026-12-01,2026-12-31,20",
    ],
}

SAMPLE_CSV_TEMPLATE = (
    SAMPLE_CSV_HEADER
    + "\n"
    + "\n".join(SAMPLE_CSV_ROWS_BY_ROUTE["vfs-pk-jp"][:1] + SAMPLE_CSV_ROWS_BY_ROUTE["vfs-pk-nl"])
    + "\n"
)

app = FastAPI(title="Alamia Operator Console", version="0.2.0")

_PUBLIC_API_PATHS = frozenset({
    "/api/status",
    "/api/routes",
    "/api/clients/template",
    "/api/auth/session",
    "/api/auth/login",
    "/api/auth/logout",
})


@app.middleware("http")
async def require_staff_auth_middleware(request: Request, call_next: Any) -> Any:
    path = request.url.path
    if path.startswith("/api/") and path not in _PUBLIC_API_PATHS:
        if state.control_plane.is_configured():
            session = state.control_plane.session_info()
            if session.get("auth_required"):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Staff sign-in required. Sign in with your Control Plane staff account."},
                )
    return await call_next(request)


class StaffLoginRequest(BaseModel):
    email: str
    password: str
    tenant_id: str = ""
    worker_name: str = ""


class RunRequest(BaseModel):
    route_code: str
    mode: str = "monitor"  # monitor | execute
    client_id: int | None = None
    client_index: int | None = None
    cdp_url: str | None = None
    headless: bool = False


class PollerStartRequest(BaseModel):
    min_interval_sec: int = 180
    max_interval_sec: int = 360
    auto_book: bool = True
    cdp_url: str | None = None


class ClientStatusUpdate(BaseModel):
    status: str
    reference_number: str | None = None


class ClientFieldsUpdate(BaseModel):
    firstname: str | None = None
    surname: str | None = None
    dateofbirth: str | None = None
    gender: str | None = None
    nationality: str | None = None
    passportnumber: str | None = None
    passport_expiry: str | None = None
    email: str | None = None
    phone_prefix: str | None = None
    phone_number: str | None = None
    route_code: str | None = None
    location_code: str | None = None
    category_code: str | None = None
    sub_category_code: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    priority: int | None = None


class ClientCreateRequest(BaseModel):
    firstname: str
    surname: str
    dateofbirth: str
    gender: str = "M"
    nationality: str = "PK"
    passportnumber: str
    passport_expiry: str
    email: str
    phone_prefix: str = "+92"
    phone_number: str
    route_code: str = ""
    location_code: str = ""
    category_code: str = ""
    sub_category_code: str = ""
    date_from: str = ""
    date_to: str = ""
    priority: int = 100


class SyncCatalogRequest(BaseModel):
    cdp_url: str | None = None


class AccountCreateRequest(BaseModel):
    label: str
    route_code: str
    role: str = "monitor"  # monitor | booker
    username: str
    password: str
    proxy_string: str = ""


class AccountUpdateRequest(BaseModel):
    label: str | None = None
    route_code: str | None = None
    role: str | None = None
    username: str | None = None
    password: str | None = None
    proxy_string: str | None = None
    status: str | None = None


class HitlOtpSubmission(BaseModel):
    otp_code: str


class FallbackCenterCreateRequest(BaseModel):
    location_code: str
    priority: int = 10
    allow_booking: bool = True
    enabled: bool = True


class FallbackCenterUpdateRequest(BaseModel):
    priority: int | None = None
    allow_booking: bool | None = None
    enabled: bool | None = None


class OtpModeRequest(BaseModel):
    manual_otp_only: bool


class ConsoleState:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.lock = threading.RLock()
        self.browser_lock = threading.Lock()
        self.store = ClientQueueStore(db_path)
        self.accounts = AccountPoolStore(db_path)
        self.alerts = AlertDispatcher()
        self.circuit_breaker = PortalCircuitBreaker()
        self.control_plane = ControlPlaneClient()
        self.route_sessions: dict[str, dict[str, Any]] = {}
        self.running: bool = False
        self.active_route: str | None = None
        self.active_mode: str | None = None
        self.last_result: dict[str, Any] | None = None
        self.logs: list[dict[str, str]] = []
        self.hitl_otp_needed: bool = False
        self.hitl_otp_event = threading.Event()
        self.hitl_otp_value: str | None = None
        self.manual_otp_only: bool = os.getenv("ALAMIA_OTP_MANUAL_FIRST", "").strip().lower() in ("true", "1", "yes")
        self.otp_status_hint: str = ""

    def log(self, level: str, message: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        with self.lock:
            self.logs.append({
                "timestamp": ts,
                "level": level,
                "message": message,
            })
            if len(self.logs) > 120:
                self.logs = self.logs[-120:]
        try:
            log_file = self.store.db_path.parent / "operator-console.log"
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(f"[{ts}] [{level.upper()}] {message}\n")
        except Exception:
            pass


state = ConsoleState()


def discover_routes() -> dict[str, dict[str, Any]]:
    routes: dict[str, dict[str, Any]] = {}
    for route_file in sorted(ROUTES_GLOB_ROOT.glob("*/routes/*/route.json")):
        try:
            raw = json.loads(route_file.read_text(encoding="utf-8"))
            validate_contract("PortalContext", raw)
            routes[raw["route_code"]] = {
                "path": str(route_file),
                "raw": raw,
                "summary": {
                    "route_code": raw["route_code"],
                    "domain_id": raw["domain_id"],
                    "provider_code": raw["provider_code"],
                    "adapter_key": raw["adapter_key"],
                    "origin_region": raw.get("origin_region", ""),
                    "destination_region": raw.get("destination_region", ""),
                    "base_url": raw["base_url"],
                    "otp_enabled": bool((raw.get("otp_policy") or {}).get("enabled", False)),
                    "requires_pre_otp_captcha": bool((raw.get("otp_policy") or {}).get("requires_pre_otp_captcha", False)),
                    "vac_codes": (raw.get("route_config") or {}).get("vac_codes") or (raw.get("route_config") or {}).get("vac_ids") or [],
                    "default_category_code": (raw.get("route_config") or {}).get("default_category_code") or (raw.get("route_config") or {}).get("default_appointment_type") or "",
                    "catalog": (raw.get("route_config") or {}).get("catalog") or {"centers": []},
                    "appointment_paths": (raw.get("route_config") or {}).get("appointment_paths") or [],
                    "workflow_steps": (raw.get("route_config") or {}).get("workflow_steps") or [],
                    "verification_policy": (raw.get("route_config") or {}).get("verification_policy") or {},
                    "playbook_url": state.control_plane.playbook_url(raw["route_code"]),
                },
            }
        except Exception:
            continue
    return routes


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def _find_chrome_executable() -> str | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _session_cache_key(route_code: str, account_id: int | None) -> str:
    if account_id is not None:
        return f"{route_code}::acct-{account_id}"
    return f"{route_code}::env"


def _cdp_port_for_account(account_id: int | None) -> int:
    if account_id is None:
        return 9222
    # Deterministic isolated local CDP port per pooled account (9223..9299)
    return 9222 + ((int(account_id) % 75) + 1)


def _ensure_local_chrome_cdp(port: int = 9222, *, profile_name: str = "chrome-profile") -> str | None:
    if _is_port_open("127.0.0.1", port):
        return f"http://127.0.0.1:{port}"

    chrome_exe = _find_chrome_executable()
    if not chrome_exe:
        state.log("warning", "Chrome executable not found; falling back to Playwright bundled Chromium.")
        return None

    profile_dir = REPO_ROOT / "apps" / "execution-engine" / "data" / "chrome-profiles" / profile_name
    if profile_name == "chrome-profile":
        profile_dir = REPO_ROOT / "apps" / "execution-engine" / "data" / "chrome-profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome_exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--new-window",
        "about:blank",
    ]
    popen_kwargs: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 1  # SW_SHOWNORMAL
        popen_kwargs["startupinfo"] = si
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    state.log("info", f"Chrome CDP :{port} ({profile_name}) not running — launching isolated Chrome profile...")
    subprocess.Popen(cmd, **popen_kwargs)

    deadline = time.time() + 10.0
    while time.time() < deadline:
        if _is_port_open("127.0.0.1", port):
            state.log("success", f"Chrome CDP ready on http://127.0.0.1:{port} ({profile_name}).")
            return f"http://127.0.0.1:{port}"
        time.sleep(0.4)

    state.log("warning", f"Chrome launched but CDP :{port} did not respond in time; falling back to Playwright Chromium.")
    return None


def _resolve_cdp_url(requested: str | None, *, account_id: int | None = None) -> str | None:
    cdp_target = (requested or "").strip() or None
    if not cdp_target or cdp_target in ("http://127.0.0.1:9222", "http://localhost:9222"):
        if account_id is not None:
            return _ensure_local_chrome_cdp(
                _cdp_port_for_account(account_id),
                profile_name=f"account-{account_id}",
            )
        return _ensure_local_chrome_cdp(9222, profile_name="chrome-profile")
    return cdp_target


def _wait_for_hitl_otp(account_id: str) -> str | None:
    with state.lock:
        if state.hitl_otp_value:
            val = state.hitl_otp_value
            state.hitl_otp_value = None
            state.hitl_otp_needed = False
            state.otp_status_hint = ""
            return val
        state.hitl_otp_needed = True
        state.hitl_otp_value = None
        state.otp_status_hint = ""
        state.hitl_otp_event.clear()
    state.alerts.emit(
        "AWAITING_OTP",
        "Manual OTP Required",
        f"Enter the verification code for {account_id} in the Operator Console.",
        severity="high",
        audible=True,
    )
    state.log("warning", f"Waiting for operator to enter OTP for {account_id} in Operator Console...")
    signaled = state.hitl_otp_event.wait(timeout=120)
    with state.lock:
        state.hitl_otp_needed = False
        state.otp_status_hint = ""
        val = state.hitl_otp_value
        state.hitl_otp_value = None
    return val if signaled and val else None


def _execute_portal_operation(
    route_entry: dict[str, Any],
    *,
    mode: str,
    service_targets: list[dict[str, Any]],
    applicant_list: list[dict[str, Any]],
    cdp_url: str | None = None,
    headless: bool = False,
) -> dict[str, Any]:
    load_local_env(REPO_ROOT / "apps" / "execution-engine" / ".env")
    context = PortalContext.from_dict(route_entry["raw"])
    registry = AdapterRegistry()
    register_visa_domain_adapters(registry)

    pool_role = "booker" if mode == "execute" else "monitor"
    picked = state.accounts.pick_account(context.route_code, role=pool_role)
    picked_id: int | None = None
    if picked:
        picked_id = int(picked["id"])
        if picked.get("fallback_from_monitor"):
            state.log("warning", f"No dedicated BOOKER account for {context.route_code}; using monitor '{picked['label']}'.")
        account = AccountMaterial(
            account_id=f"pool-{picked_id}-{picked['label']}",
            username=picked["username"],
            password=picked["password"],
            proxy_string=picked.get("proxy_string") or os.getenv("VFS_PROXY_STRING") or None,
            otp_auto_retrieval_consented=os.getenv("VFS_OTP_AUTO_RETRIEVAL_CONSENTED", "true").lower() in ("true", "1", "yes"),
        )
    else:
        account = AccountMaterial(
            account_id=os.getenv("VFS_PORTAL_ACCOUNT_ID", "agency-acct-1"),
            username=os.getenv("VFS_PORTAL_USERNAME", ""),
            password=os.getenv("VFS_PORTAL_PASSWORD", ""),
            proxy_string=os.getenv("VFS_PROXY_STRING") or None,
            otp_auto_retrieval_consented=os.getenv("VFS_OTP_AUTO_RETRIEVAL_CONSENTED", "true").lower() in ("true", "1", "yes"),
        )

    lease_id = ""
    client_db_id: int | None = None
    if applicant_list and isinstance(applicant_list[0], dict) and applicant_list[0].get("id"):
        try:
            client_db_id = int(applicant_list[0]["id"])
        except Exception:
            client_db_id = None

    # Fail-closed Control Plane Quota Authorization BEFORE any execute attempt
    if mode == "execute" and state.control_plane.is_configured():
        target0 = service_targets[0] if service_targets else {}
        applicant0 = applicant_list[0] if applicant_list and isinstance(applicant_list[0], dict) else {}
        idem_key = f"client-{client_db_id or 'adhoc'}-{context.route_code}-{uuid.uuid4().hex[:10]}"
        auth_res = state.control_plane.authorize_booking(
            route_code=context.route_code,
            center_code=str(target0.get("location_code") or applicant0.get("location_code") or ""),
            category_code=str(target0.get("category_code") or applicant0.get("category_code") or ""),
            sub_category_code=str(target0.get("sub_category_code") or applicant0.get("sub_category_code") or ""),
            idempotency_key=idem_key,
            applicant_hash=state.control_plane.applicant_fingerprint(applicant0),
        )
        if not auth_res.get("ok"):
            err_code = str(auth_res.get("error_code") or "QUOTA_DENIED")
            err_msg = str(auth_res.get("message") or "Booking quota denied by Alamia Control Plane.")
            state.log("error", f"Control Plane blocked booking on {context.route_code}: [{err_code}] {err_msg}")
            state.alerts.emit("QUOTA_DENIED", f"Booking Blocked ({err_code})", err_msg, severity="high", audible=True)
            res_dict = {
                "status": "FAILED",
                "provider_code": context.provider_code,
                "route_code": context.route_code,
                "operation": mode,
                "error_code": err_code,
                "message": err_msg,
                "data": {"remaining_quota": auth_res.get("remaining_quota", 0)},
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }
            with state.lock:
                state.last_result = res_dict
            return res_dict
        lease_id = str(auth_res.get("lease_id") or "")
        if client_db_id is not None and lease_id:
            state.store.set_lease_id(client_db_id, lease_id)
        state.log("info", f"Control Plane lease authorized ({lease_id[:8]}...) — remaining quota: {auth_res.get('remaining_quota')}.")

    providers = []
    webhook_url = os.getenv("OTP_WEBHOOK_POLL_URL") or state.control_plane.otp_poll_url()
    webhook_token = os.getenv("OTP_WEBHOOK_API_TOKEN") or state.control_plane.worker_token or None
    with state.lock:
        manual_only = bool(state.manual_otp_only)
    if webhook_url and not manual_only:
        raw_webhook_fetcher = build_webhook_otp_fetcher(
            webhook_url,
            api_token=webhook_token,
            recipient=account.username or account.account_id,
            route_code=context.route_code,
            lease_id=lease_id or None,
            since_iso=datetime.now(timezone.utc).isoformat(),
            timeout_seconds=45,
            abort_event=state.hitl_otp_event,
        )

        def _fetch_with_hitl_race(acct_id: str) -> str | None:
            with state.lock:
                state.hitl_otp_needed = True
                state.hitl_otp_value = None
                state.otp_status_hint = (
                    "Waiting for auto-OTP webhook (up to 45s) — or type OTP below anytime to submit immediately."
                )
                state.hitl_otp_event.clear()
            code = raw_webhook_fetcher(acct_id)
            if code:
                with state.lock:
                    state.hitl_otp_needed = False
                    state.otp_status_hint = ""
                    state.hitl_otp_value = None
                return code
            return None

        providers.append(WebhookOtpProvider(_fetch_with_hitl_race))
    providers.append(ManualHitlOtpProvider(_wait_for_hitl_otp))
    resolver = CompositeOtpResolver(providers)
    executor = TaskExecutor(registry=registry, otp_resolver=resolver)

    prewarmed_urn = ""
    if applicant_list and isinstance(applicant_list[0], dict):
        prewarmed_urn = str(applicant_list[0].get("prewarmed_urn") or "").strip()

    task = {
        "operation": mode,
        "stop_before_payment": True,
        "service_targets": service_targets,
        "applicant_list": applicant_list,
        "prewarmed_urn": prewarmed_urn,
    }

    session_key = _session_cache_key(context.route_code, picked_id)
    cdp_target = _resolve_cdp_url(cdp_url, account_id=picked_id)
    with state.lock:
        cached = dict(state.route_sessions.get(session_key) or {})

    def _report_lease_for_result(res_payload: dict[str, Any]) -> None:
        if not lease_id:
            return
        st = str(res_payload.get("status") or "").upper()
        err = str(res_payload.get("error_code") or "").upper()
        ref_no = str(((res_payload.get("data") or {}).get("reference_number")) or "")
        msg = str(res_payload.get("message") or "")
        if st == "BOOKED":
            state.control_plane.report_booking(lease_id, "BOOKED", portal_ref_no=ref_no, message=msg)
        elif st == "STOPPED_BEFORE_PAYMENT":
            state.control_plane.report_booking(lease_id, "AWAITING_PAYMENT", portal_ref_no=ref_no, message=msg)
        elif st == "NO_SLOTS" or err == "NO_SLOTS_AVAILABLE":
            state.control_plane.report_booking(lease_id, "NO_SLOTS", message=msg)
        else:
            state.control_plane.report_booking(lease_id, "FAILED", portal_ref_no=ref_no, message=msg)

    with state.browser_lock:
        acct_tag = f"{context.route_code} [{account.account_id}]"
        if cached.get("auth_token"):
            state.log("info", f"Checking for live authenticated tab to reuse for {acct_tag}...")
        else:
            state.log("info", f"Opening {context.base_url}/login in isolated browser profile for {acct_tag}...")

        try:
            with LiveBrowserSession(
                context,
                account,
                headless=headless,
                cdp_url=cdp_target,
                keep_tab_open=True,
                cached_auth_token=cached.get("auth_token"),
                cached_headers=cached.get("observed_headers"),
            ) as session:
                if session.auth_token:
                    with state.lock:
                        state.route_sessions[session_key] = {
                            "auth_token": session.auth_token,
                            "observed_headers": dict(session.observed_headers),
                            "account_id": picked_id,
                            "route_code": context.route_code,
                        }
                if not session.reused_session and picked_id is not None:
                    state.accounts.record_login(picked_id)
                action_label = "Reused live session" if session.reused_session else "Authenticated"
                state.log("info", f"{action_label} on {acct_tag} (token_captured={bool(session.auth_token)}). Running {mode}...")

                # Hybrid VFS Execution: use visible Playwright UI Booker for `execute`
                if mode == "execute" and context.adapter_key == "vfs" and session.page is not None and applicant_list:
                    def _fetch_payment_3ds_otp(card: dict[str, Any]) -> str | None:
                        last4 = str(card.get("card_last4") or "****")
                        phone = str(card.get("registered_phone") or "")
                        with state.lock:
                            pay_manual_only = bool(state.manual_otp_only)

                        if webhook_url and not pay_manual_only:
                            with state.lock:
                                state.hitl_otp_needed = True
                                state.hitl_otp_value = None
                                state.otp_status_hint = (
                                    f"Waiting for 3DS SMS OTP for card ••••{last4} ({phone}) — "
                                    "or type OTP below anytime to submit immediately."
                                )
                                state.hitl_otp_event.clear()

                            fetcher = build_webhook_otp_fetcher(
                                webhook_url,
                                api_token=webhook_token,
                                recipient=phone,
                                route_code=context.route_code,
                                lease_id=lease_id or None,
                                channel="sms",
                                card_last4=last4,
                                purpose="payment_3ds",
                                since_iso=datetime.now(timezone.utc).isoformat(),
                                timeout_seconds=60,
                                abort_event=state.hitl_otp_event,
                            )
                            code = fetcher(phone)
                            if code:
                                with state.lock:
                                    state.hitl_otp_needed = False
                                    state.otp_status_hint = ""
                                    state.hitl_otp_value = None
                                return code

                        return _wait_for_hitl_otp(f"Card ••••{last4} ({phone})")

                    ui_booker = VFSUiBooker(
                        context,
                        account,
                        otp_resolver=resolver,
                        payment_card_provider=(
                            (lambda: state.control_plane.get_authorized_payment_card(context.route_code))
                            if state.control_plane.is_configured()
                            else None
                        ),
                        payment_otp_fetcher=_fetch_payment_3ds_otp,
                        log_fn=state.log,
                    )
                    res_dict = ui_booker.execute_booking(session.page, applicant_list[0])
                    res_dict["lease_id"] = lease_id
                    res_dict["completed_at"] = datetime.now(timezone.utc).isoformat()
                    _report_lease_for_result(res_dict)
                    if (
                        picked_id is not None
                        and str(res_dict.get("error_code") or "").upper() in ("OTP_BLOCKED", "OTP_RATE_LIMITED")
                    ):
                        state.accounts.quarantine_account(
                            picked_id,
                            hours=2.5,
                            reason=str(res_dict.get("message") or "OTP rate limit"),
                            status="COOLDOWN_OTP_BLOCK",
                        )
                    with state.lock:
                        state.last_result = res_dict
                    return res_dict

                result = executor.run(
                    context,
                    account,
                    task,
                    adapter_kwargs={
                        "http_client": session.http_client,
                        "pre_auth_token": session.auth_token,
                        "pre_auth_cookies": session.cookies,
                    },
                )
                if result.status == "STOPPED_BEFORE_PAYMENT":
                    pay_url = (result.data or {}).get("payment_url")
                    state.log("success", f"Bringing Chrome tab to front for Payment Handoff ({pay_url or 'live tab'})...")
                    session.open_payment_handoff(pay_url)
        except AdapterError as exc:
            if lease_id:
                state.control_plane.report_booking(lease_id, "FAILED", message=str(exc))
            if exc.error_code == "ACCOUNT_RESTRICTED_429001":
                with state.lock:
                    state.route_sessions.pop(session_key, None)
                if picked_id is not None:
                    state.accounts.quarantine_account(picked_id, hours=24, reason=str(exc))
                no_healthy = not state.accounts.has_healthy_account(context.route_code, role=pool_role)
                res_dict = {
                    "status": "FAILED",
                    "provider_code": context.provider_code,
                    "route_code": context.route_code,
                    "operation": mode,
                    "error_code": "ACCOUNT_RESTRICTED_429001",
                    "message": str(exc),
                    "no_healthy_accounts": no_healthy,
                    "data": {},
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                }
                with state.lock:
                    state.last_result = res_dict
                return res_dict
            raise

        # Invalidate cached token immediately if portal returned 401 or 429001
        if result.error_code in ("ACCOUNT_INVALID", "ACCOUNT_RESTRICTED_429001"):
            with state.lock:
                state.route_sessions.pop(session_key, None)
        if result.error_code == "ACCOUNT_RESTRICTED_429001" and picked_id is not None:
            state.accounts.quarantine_account(picked_id, hours=24, reason=result.message or "429001")

    res_dict = {
        "status": result.status,
        "provider_code": result.provider_code,
        "route_code": result.route_code,
        "operation": result.operation,
        "error_code": result.error_code,
        "message": result.message,
        "lease_id": lease_id,
        "data": result.data,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    _report_lease_for_result(res_dict)
    with state.lock:
        state.last_result = res_dict
    return res_dict


def _poller_poll_fn(route_entry: dict[str, Any], targets: list[dict[str, Any]], cdp_url: str | None) -> dict[str, Any]:
    return _execute_portal_operation(
        route_entry,
        mode="monitor",
        service_targets=targets,
        applicant_list=[],
        cdp_url=cdp_url,
        headless=False,
    )


def _poller_book_fn(route_entry: dict[str, Any], client: dict[str, Any], cdp_url: str | None) -> dict[str, Any]:
    loc = str(client.get("location_code") or "").strip()
    cat = str(client.get("category_code") or "").strip()
    subcat = str(client.get("sub_category_code") or "").strip()
    if not loc or not cat:
        return {
            "status": "FAILED",
            "error_code": "CLIENT_CONFIG_INCOMPLETE",
            "message": "Client record missing explicit location_code or category_code; refusing to guess defaults.",
            "data": {},
        }
    targets = [{
        "service_code": f"{loc}:{cat}:{subcat}",
        "location_code": loc,
        "category_code": cat,
        "sub_category_code": subcat,
        "date_from": client.get("date_from", ""),
        "date_to": client.get("date_to", ""),
    }]
    return _execute_portal_operation(
        route_entry,
        mode="execute",
        service_targets=targets,
        applicant_list=[client],
        cdp_url=cdp_url,
        headless=False,
    )


def _poller_prewarm_fn(route_entry: dict[str, Any], client: dict[str, Any], cdp_url: str | None) -> dict[str, Any]:
    rc = route_entry["raw"].get("route_config") or {}
    default_vac = (rc.get("vac_codes") or [""])[0]
    default_cat = rc.get("default_category_code", "")
    loc = client.get("location_code") or default_vac
    cat = client.get("category_code") or default_cat
    targets = [{
        "service_code": f"{loc}:{cat}",
        "location_code": loc,
        "category_code": cat,
    }]
    return _execute_portal_operation(
        route_entry,
        mode="prewarm",
        service_targets=targets,
        applicant_list=[client],
        cdp_url=cdp_url,
        headless=False,
    )


def _orchestrator_check_availability(
    route_entry: dict[str, Any],
    location_code: str,
    category_code: str,
    sub_category_code: str,
) -> dict[str, Any]:
    targets = [{
        "service_code": f"{location_code}:{category_code}:{sub_category_code}",
        "location_code": location_code,
        "category_code": category_code,
        "sub_category_code": sub_category_code,
    }]
    res = _execute_portal_operation(
        route_entry,
        mode="monitor",
        service_targets=targets,
        applicant_list=[],
        cdp_url=poller.cdp_url,
        headless=False,
    )
    err_code = str(res.get("error_code") or "")
    if err_code:
        return {"available": False, "error_code": err_code}
    findings = (res.get("data") or {}).get("findings") or []
    for f in findings:
        vac = str(f.get("vac_code") or f.get("vac_id") or "")
        if not vac or vac == location_code:
            return {
                "available": bool(f.get("available")),
                "earliest_date": str(f.get("earliest_date") or ""),
                "error_code": str(f.get("error_code") or ""),
            }
    return {"available": False}


def _orchestrator_book_fn(
    route_entry: dict[str, Any],
    client: dict[str, Any],
    chosen_location: str,
) -> dict[str, Any]:
    effective_client = {**client, "location_code": chosen_location}
    return _poller_book_fn(route_entry, effective_client, poller.cdp_url)


orchestrator = BookingOrchestrator(
    store=state.store,
    circuit_breaker=state.circuit_breaker,
    alerts=state.alerts,
    check_availability_fn=_orchestrator_check_availability,
    book_fn=_orchestrator_book_fn,
)

poller = SmartPoller(
    store=state.store,
    alerts=state.alerts,
    routes_provider=discover_routes,
    poll_fn=_poller_poll_fn,
    book_fn=_poller_book_fn,
    prewarm_fn=_poller_prewarm_fn,
    log_fn=state.log,
    orchestrator=orchestrator,
)


def _run_worker_job(route_entry: dict[str, Any], req: RunRequest) -> None:
    chosen_client: dict[str, Any] = {}
    try:
        persisted_clients = state.store.list_clients()
        if req.client_id is not None:
            chosen_client = state.store.get_client(req.client_id) or {}
        elif req.client_index is not None and 0 <= req.client_index < len(persisted_clients):
            chosen_client = persisted_clients[req.client_index]
        elif persisted_clients:
            chosen_client = persisted_clients[0]

        rc = route_entry["raw"].get("route_config") or {}
        vac_codes = rc.get("vac_codes") or []
        default_cat = rc.get("default_category_code", "")
        if chosen_client.get("location_code"):
            subcat = str(chosen_client.get("sub_category_code") or "").strip()
            cat = str(chosen_client.get("category_code") or default_cat).strip()
            targets = [{
                "service_code": f"{chosen_client['location_code']}:{cat}:{subcat}",
                "location_code": chosen_client["location_code"],
                "category_code": cat,
                "sub_category_code": subcat,
                "date_from": chosen_client.get("date_from", ""),
                "date_to": chosen_client.get("date_to", ""),
            }]
        elif vac_codes:
            targets = [{"service_code": f"{v}:{default_cat}", "location_code": v, "category_code": default_cat} for v in vac_codes]
        else:
            targets = [{"service_code": "default"}]

        if req.mode == "execute" and chosen_client.get("id"):
            state.store.update_status(chosen_client["id"], "BOOKING", last_error="")

        res_dict = _execute_portal_operation(
            route_entry,
            mode=req.mode,
            service_targets=targets,
            applicant_list=[chosen_client] if chosen_client else [],
            cdp_url=req.cdp_url,
            headless=req.headless,
        )

        status = res_dict["status"]
        ref_no = str((res_dict.get("data") or {}).get("reference_number") or "")
        if req.mode == "execute" and chosen_client.get("id"):
            if status == "STOPPED_BEFORE_PAYMENT":
                state.store.update_status(chosen_client["id"], "AWAITING_PAYMENT", reference_number=ref_no, last_error="")
                state.alerts.emit(
                    "AWAITING_PAYMENT",
                    f"Payment Required: {chosen_client['firstname']} {chosen_client['surname']}",
                    f"Slot secured on {req.route_code.upper()}. Ref: {ref_no or 'see browser'}. Complete payment in Chrome.",
                    severity="critical",
                    route_code=req.route_code,
                    client_id=chosen_client["id"],
                    reference_number=ref_no,
                    audible=True,
                )
            elif status == "COMPLETED":
                state.store.update_status(chosen_client["id"], "BOOKED", reference_number=ref_no, last_error="")
            else:
                state.store.update_status(chosen_client["id"], "FAILED", last_error=res_dict.get("message") or "")

        state.log(
            "success" if status in ("COMPLETED", "STOPPED_BEFORE_PAYMENT") else "error",
            f"Run finished: {status} {res_dict.get('message', '')}",
        )
    except Exception as exc:
        if req.mode == "execute" and chosen_client.get("id"):
            state.store.update_status(chosen_client["id"], "FAILED", last_error=str(exc))
        with state.lock:
            state.last_result = {"status": "FAILED", "error_code": "RUNTIME_ERROR", "message": str(exc)}
        state.log("error", f"Run failed: {exc}")
    finally:
        with state.lock:
            state.running = False
            state.hitl_otp_needed = False


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(
        content=(STATIC_DIR / "index.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@app.get("/api/routes")
def get_routes() -> dict[str, Any]:
    routes = discover_routes()
    return {"routes": [r["summary"] for r in routes.values()]}


def _attach_fallbacks(clients: list[dict[str, Any]], routes: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    fb_map = state.store.list_all_fallback_centers_by_client()
    routes_map = routes if routes is not None else discover_routes()
    enriched: list[dict[str, Any]] = []
    for c in clients:
        rc = ((routes_map.get(c.get("route_code", "")) or {}).get("raw") or {}).get("route_config") or {}
        path_entry = resolve_appointment_path(
            rc,
            str(c.get("location_code") or ""),
            str(c.get("category_code") or ""),
            str(c.get("sub_category_code") or ""),
        )
        enriched.append({
            **c,
            "fallback_centers": fb_map.get(int(c["id"]), []),
            "path_status": str((path_entry or {}).get("status") or ("UNTRACKED" if rc.get("appointment_paths") else "")),
            "path_bookable": bool((path_entry or {}).get("bookable", not bool(rc.get("appointment_paths")))),
        })
    return enriched


@app.get("/api/clients")
def list_clients(status: str | None = None, route_code: str | None = None) -> dict[str, Any]:
    clients = _attach_fallbacks(state.store.list_clients(status=status, route_code=route_code))
    return {"count": len(clients), "clients": clients}


@app.get("/api/clients/template")
def download_client_template(route_code: str | None = None) -> PlainTextResponse:
    if route_code and route_code in SAMPLE_CSV_ROWS_BY_ROUTE:
        body = SAMPLE_CSV_HEADER + "\n" + "\n".join(SAMPLE_CSV_ROWS_BY_ROUTE[route_code]) + "\n"
        fname = f"alamia-clients-{route_code}.csv"
    else:
        body = SAMPLE_CSV_TEMPLATE
        fname = "alamia-clients-template.csv"
    return PlainTextResponse(
        content=body,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@app.post("/api/clients/upload")
async def upload_clients(file: UploadFile = File(...)) -> dict[str, Any]:
    suffix = Path(file.filename or "clients.csv").suffix.lower()
    if suffix not in (".csv", ".json"):
        raise HTTPException(status_code=400, detail="Only .csv and .json client files are supported.")
    content = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        loaded = load_clients(tmp_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    # Intake-Level Quota Gate: verify each route in the uploaded file fits remaining Control Plane quota
    if state.control_plane.is_configured():
        counts_by_route: dict[str, int] = {}
        existing_status_by_key = {
            (str(c.get("passportnumber") or "").upper(), str(c.get("route_code") or "")): str(c.get("status") or "")
            for c in state.store.list_clients()
        }
        for rec in loaded:
            rc = str(rec.get("route_code") or "").strip()
            pp = str(rec.get("passportnumber") or "").strip().upper()
            if not rc:
                continue
            prev_status = existing_status_by_key.get((pp, rc), "")
            # Existing active or BOOKED rows do not add a new active slot (BOOKED is skipped by import_records)
            if prev_status in ("QUEUED", "BOOKING", "AWAITING_OTP", "AWAITING_PAYMENT", "BOOKED"):
                continue
            counts_by_route[rc] = counts_by_route.get(rc, 0) + 1
            existing_status_by_key[(pp, rc)] = "QUEUED"
        for rc, adding_n in counts_by_route.items():
            active_n = state.store.count_active_by_route(rc)
            allowed, reason, _ = state.control_plane.check_intake_quota(rc, active_n, adding_n)
            if not allowed:
                raise HTTPException(status_code=402, detail=reason)

    summary = state.store.import_records(loaded)
    persisted = state.store.list_clients()
    state.log(
        "success",
        f"Imported {file.filename} into SQLite queue: {summary['inserted']} added, {summary['updated']} updated, {summary['skipped_locked']} preserved.",
    )
    return {"count": len(persisted), "import_summary": summary, "clients": persisted}


@app.post("/api/clients")
def create_client(body: ClientCreateRequest) -> dict[str, Any]:
    rc = (body.route_code or "").strip()
    pp = (body.passportnumber or "").strip().upper()
    if rc and state.control_plane.is_configured():
        existing = next(
            (c for c in state.store.list_clients(route_code=rc) if str(c.get("passportnumber") or "").upper() == pp),
            None,
        )
        prev_status = str((existing or {}).get("status") or "")
        if prev_status not in ("QUEUED", "BOOKING", "AWAITING_OTP", "AWAITING_PAYMENT", "BOOKED"):
            active_n = state.store.count_active_by_route(rc)
            allowed, reason, _ = state.control_plane.check_intake_quota(rc, active_n, 1)
            if not allowed:
                raise HTTPException(status_code=402, detail=reason)
    created = state.store.create_client(body.model_dump())
    state.log("success", f"Added client #{created['id']} ({created['firstname']} {created['surname']}) to SQLite queue.")
    return {"client": created}


@app.put("/api/clients/{client_id}")
def edit_client(client_id: int, body: ClientFieldsUpdate) -> dict[str, Any]:
    existing = state.store.get_client(client_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    new_rc = (body.route_code or "").strip() if body.route_code is not None else str(existing.get("route_code") or "")
    old_rc = str(existing.get("route_code") or "")
    if (
        new_rc
        and new_rc != old_rc
        and existing.get("status") in ("QUEUED", "BOOKING", "AWAITING_OTP", "AWAITING_PAYMENT")
        and state.control_plane.is_configured()
    ):
        active_n = state.store.count_active_by_route(new_rc)
        allowed, reason, _ = state.control_plane.check_intake_quota(new_rc, active_n, 1)
        if not allowed:
            raise HTTPException(status_code=402, detail=reason)
    updated = state.store.update_client(client_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    state.log("info", f"Updated details for client #{client_id} ({updated['firstname']} {updated['surname']}).")
    return {"client": updated}


@app.patch("/api/clients/{client_id}/status")
def update_client_status(client_id: int, body: ClientStatusUpdate) -> dict[str, Any]:
    if body.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{body.status}'.")
    existing = state.store.get_client(client_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    rc = str(existing.get("route_code") or "").strip()
    if (
        body.status == "QUEUED"
        and existing.get("status") not in ("QUEUED", "BOOKING", "AWAITING_OTP", "AWAITING_PAYMENT")
        and rc
        and state.control_plane.is_configured()
    ):
        active_n = state.store.count_active_by_route(rc)
        allowed, reason, _ = state.control_plane.check_intake_quota(rc, active_n, 1)
        if not allowed:
            raise HTTPException(status_code=402, detail=reason)
    updated = state.store.update_status(client_id, body.status, reference_number=body.reference_number)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    lease_id = str(updated.get("lease_id") or "").strip()
    if lease_id and state.control_plane.is_configured():
        if body.status == "BOOKED":
            ref_no = str(body.reference_number or updated.get("reference_number") or "")
            res = state.control_plane.report_booking(lease_id, "BOOKED", portal_ref_no=ref_no)
            if res.get("ok"):
                state.log("success", f"Control Plane settled BOOKED lease {lease_id[:8]}... (remaining quota: {res.get('remaining_quota')}).")
        elif body.status in ("FAILED", "PAUSED"):
            state.control_plane.report_booking(lease_id, "CANCELLED", message=f"Operator set status to {body.status}")
    state.log("info", f"Client #{client_id} status updated to {body.status}.")
    return {"client": updated}


@app.delete("/api/clients/{client_id}")
def delete_client(client_id: int) -> dict[str, Any]:
    if not state.store.delete_client(client_id):
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    state.log("info", f"Removed client #{client_id} from queue.")
    return {"deleted": True, "id": client_id}


@app.get("/api/clients/{client_id}/fallbacks")
def list_client_fallbacks(client_id: int) -> dict[str, Any]:
    client = state.store.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    return {
        "client_id": client_id,
        "primary_location": client.get("location_code", ""),
        "fallbacks": state.store.list_fallback_centers(client_id),
        "audits": state.store.list_fallback_audits(client_id)[-20:],
    }


@app.post("/api/clients/{client_id}/fallbacks")
def add_client_fallback(client_id: int, body: FallbackCenterCreateRequest) -> dict[str, Any]:
    client = state.store.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    loc = body.location_code.strip()
    if not loc:
        raise HTTPException(status_code=400, detail="location_code cannot be empty.")
    if loc == (client.get("location_code") or "").strip():
        raise HTTPException(status_code=400, detail="Fallback center cannot be the same as the client's primary center.")
    fb = state.store.add_fallback_center(
        client_id,
        loc,
        priority=body.priority,
        allow_booking=body.allow_booking,
        enabled=body.enabled,
    )
    state.store.record_fallback_audit(
        client_id,
        client.get("route_code", ""),
        loc,
        "FALLBACK_ADDED",
        f"priority={body.priority}, allow_booking={body.allow_booking}",
    )
    state.log(
        "success",
        f"Added fallback center {loc} for client #{client_id} (priority={body.priority}, allow_booking={body.allow_booking}).",
    )
    return {"fallback": fb}


@app.patch("/api/clients/{client_id}/fallbacks/{location_code}")
def update_client_fallback(client_id: int, location_code: str, body: FallbackCenterUpdateRequest) -> dict[str, Any]:
    client = state.store.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    fb = state.store.update_fallback_center(
        client_id,
        location_code,
        priority=body.priority,
        allow_booking=body.allow_booking,
        enabled=body.enabled,
    )
    if not fb:
        raise HTTPException(status_code=404, detail=f"Fallback center '{location_code}' not found for client #{client_id}.")
    state.store.record_fallback_audit(
        client_id,
        client.get("route_code", ""),
        location_code.strip(),
        "FALLBACK_UPDATED",
        f"enabled={bool(fb['enabled'])}, allow_booking={bool(fb['allow_booking'])}, priority={fb['priority']}",
    )
    state.log(
        "info",
        f"Updated fallback {location_code} for client #{client_id} (enabled={bool(fb['enabled'])}, allow_booking={bool(fb['allow_booking'])}).",
    )
    return {"fallback": fb}


@app.post("/api/clients/{client_id}/fallbacks/{location_code}/revoke")
def revoke_client_fallback(client_id: int, location_code: str) -> dict[str, Any]:
    client = state.store.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client #{client_id} not found.")
    if not state.store.revoke_fallback_center(client_id, location_code):
        raise HTTPException(status_code=404, detail=f"Fallback center '{location_code}' not found for client #{client_id}.")
    state.store.record_fallback_audit(
        client_id,
        client.get("route_code", ""),
        location_code.strip(),
        "FALLBACK_REVOKED",
        "Revoked by operator",
    )
    state.log("warning", f"Revoked fallback center {location_code} consent for client #{client_id}.")
    return {"revoked": True, "client_id": client_id, "location_code": location_code.strip()}


@app.get("/api/fallbacks/audits")
def list_fallback_audits(client_id: int | None = None) -> dict[str, Any]:
    audits = state.store.list_fallback_audits(client_id=client_id)
    return {"count": len(audits), "audits": audits[-50:]}


@app.post("/api/routes/{route_code}/sync-catalog")
def sync_route_catalog(route_code: str, req: SyncCatalogRequest) -> dict[str, Any]:
    routes = discover_routes()
    if route_code not in routes:
        raise HTTPException(status_code=404, detail=f"Unknown route_code '{route_code}'.")
    route_entry = routes[route_code]
    load_local_env(REPO_ROOT / "apps" / "execution-engine" / ".env")
    context = PortalContext.from_dict(route_entry["raw"])
    if context.adapter_key != "vfs":
        raise HTTPException(status_code=400, detail="Live catalog sync is currently supported for VFS routes.")

    picked = state.accounts.pick_account(context.route_code, role="monitor")
    picked_id = int(picked["id"]) if picked else None
    if picked:
        account = AccountMaterial(
            account_id=f"pool-{picked_id}-{picked['label']}",
            username=picked["username"],
            password=picked["password"],
            proxy_string=picked.get("proxy_string") or os.getenv("VFS_PROXY_STRING") or None,
        )
    else:
        account = AccountMaterial(
            account_id=os.getenv("VFS_PORTAL_ACCOUNT_ID", "agency-acct-1"),
            username=os.getenv("VFS_PORTAL_USERNAME", ""),
            password=os.getenv("VFS_PORTAL_PASSWORD", ""),
            proxy_string=os.getenv("VFS_PROXY_STRING") or None,
        )
    session_key = _session_cache_key(context.route_code, picked_id)
    cdp_target = _resolve_cdp_url(req.cdp_url, account_id=picked_id)
    with state.lock:
        cached = dict(state.route_sessions.get(session_key) or {})

    with state.browser_lock:
        state.log("info", f"Syncing live VFS catalog (Centers -> Categories -> Sub-Categories) for {route_code}...")
        with LiveBrowserSession(
            context,
            account,
            headless=False,
            cdp_url=cdp_target,
            keep_tab_open=True,
            cached_auth_token=cached.get("auth_token"),
            cached_headers=cached.get("observed_headers"),
        ) as session:
            if session.auth_token:
                with state.lock:
                    state.route_sessions[session_key] = {
                        "auth_token": session.auth_token,
                        "observed_headers": dict(session.observed_headers),
                        "account_id": picked_id,
                        "route_code": context.route_code,
                    }
            try:
                catalog = sync_vfs_route_catalog(
                    session.page,
                    context,
                    Path(route_entry["path"]),
                    auth_token=session.auth_token,
                    observed_headers=session.observed_headers,
                )
            except Exception as exc:
                state.log("error", f"Catalog sync failed for {route_code}: {exc}")
                raise HTTPException(status_code=500, detail=str(exc)) from exc

    centers_count = len(catalog.get("centers") or [])
    state.log("success", f"Synced live VFS catalog for {route_code}: {centers_count} center(s) saved to route.json.")
    return {"synced": True, "route_code": route_code, "catalog": catalog}


@app.get("/api/accounts")
def list_portal_accounts(route_code: str | None = None) -> dict[str, Any]:
    accounts = state.accounts.list_accounts(route_code=route_code)
    return {"count": len(accounts), "accounts": accounts}


@app.post("/api/accounts")
def create_portal_account(body: AccountCreateRequest) -> dict[str, Any]:
    if body.role.strip().lower() not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be 'monitor' or 'booker'.")
    try:
        acct = state.accounts.create_account(
            label=body.label,
            route_code=body.route_code,
            role=body.role,
            username=body.username,
            password=body.password,
            proxy_string=body.proxy_string,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    state.log("success", f"Added {acct['role'].upper()} account '{acct['label']}' for {acct['route_code']}.")
    return {"account": acct}


@app.put("/api/accounts/{account_id}")
def update_portal_account(account_id: int, body: AccountUpdateRequest) -> dict[str, Any]:
    try:
        acct = state.accounts.update_account(account_id, body.model_dump(exclude_none=True))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not acct:
        raise HTTPException(status_code=404, detail=f"Account #{account_id} not found.")
    state.log("info", f"Updated portal account #{account_id} ({acct['label']}).")
    return {"account": acct}


@app.post("/api/accounts/{account_id}/release")
def release_portal_account(account_id: int) -> dict[str, Any]:
    acct = state.accounts.release_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail=f"Account #{account_id} not found.")
    state.log("info", f"Released portal account #{account_id} ({acct['label']}) from cooldown.")
    return {"account": acct}


@app.delete("/api/accounts/{account_id}")
def delete_portal_account(account_id: int) -> dict[str, Any]:
    if not state.accounts.delete_account(account_id):
        raise HTTPException(status_code=404, detail=f"Account #{account_id} not found.")
    state.log("info", f"Removed portal account #{account_id}.")
    return {"deleted": True, "id": account_id}


@app.post("/api/poller/start")
def start_poller(req: PollerStartRequest) -> dict[str, Any]:
    return poller.start(
        min_interval_sec=req.min_interval_sec,
        max_interval_sec=req.max_interval_sec,
        auto_book=req.auto_book,
        cdp_url=req.cdp_url,
    )


@app.post("/api/poller/stop")
def stop_poller() -> dict[str, Any]:
    return poller.stop()


@app.post("/api/poller/routes/{route_code}/resume")
def resume_poller_route(route_code: str) -> dict[str, Any]:
    state.circuit_breaker.reset(route_code)
    poller.resume_route(route_code)
    return {"resumed": True, "route_code": route_code}


@app.post("/api/alerts/{alert_id}/ack")
def ack_alert(alert_id: int) -> dict[str, Any]:
    if not state.alerts.acknowledge(alert_id):
        raise HTTPException(status_code=404, detail="Alert not found.")
    return {"acknowledged": True, "id": alert_id}


@app.post("/api/alerts/ack-all")
def ack_all_alerts() -> dict[str, Any]:
    return {"acknowledged_count": state.alerts.acknowledge_all()}


@app.post("/api/alerts/test")
def trigger_test_alert() -> dict[str, Any]:
    alert = state.alerts.emit(
        "TEST_ALERT",
        "Operator Alert Test",
        "Audible chime and desktop notification test triggered.",
        severity="high",
        audible=True,
    )
    return {"alert": alert}


@app.post("/api/run")
def start_run(req: RunRequest) -> dict[str, Any]:
    routes = discover_routes()
    if req.route_code not in routes:
        raise HTTPException(status_code=404, detail=f"Unknown route_code '{req.route_code}'.")
    if req.mode not in ("monitor", "execute"):
        raise HTTPException(status_code=400, detail="mode must be 'monitor' or 'execute'.")

    with state.lock:
        if state.running:
            raise HTTPException(status_code=409, detail="A portal run is already in progress.")
        if req.mode == "execute" and not state.store.list_clients():
            raise HTTPException(status_code=400, detail="Import a clients.csv or clients.json file before running Assisted Booking.")

    if req.mode == "execute" and state.control_plane.is_configured():
        allowed, reason, _ = state.control_plane.check_intake_quota(req.route_code, active_client_count=0, adding_count=1)
        if not allowed:
            state.log("error", f"Blocked Book Now on {req.route_code}: {reason}")
            raise HTTPException(status_code=402, detail=reason)

    with state.lock:
        if state.running:
            raise HTTPException(status_code=409, detail="A portal run is already in progress.")
        state.running = True
        state.active_route = req.route_code
        state.active_mode = req.mode
        state.last_result = None

    thread = threading.Thread(target=_run_worker_job, args=(routes[req.route_code], req), daemon=True)
    thread.start()
    return {"started": True, "route_code": req.route_code, "mode": req.mode}


@app.post("/api/cancel")
def cancel_run() -> dict[str, Any]:
    with state.lock:
        state.running = False
        state.hitl_otp_needed = False
        state.hitl_otp_event.set()
    state.log("warning", "Operator reset/cancelled current run state.")
    return {"cancelled": True}


@app.post("/api/hitl/otp")
def submit_hitl_otp(body: HitlOtpSubmission) -> dict[str, Any]:
    code = body.otp_code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="OTP code cannot be empty.")
    with state.lock:
        state.hitl_otp_value = code
        state.hitl_otp_event.set()
    state.log("info", "Operator submitted HITL OTP code.")
    return {"accepted": True}


@app.post("/api/hitl/otp/regenerate")
def request_regenerate_otp() -> dict[str, Any]:
    with state.lock:
        if not state.hitl_otp_needed:
            raise HTTPException(status_code=409, detail="No active OTP prompt to regenerate.")
        state.hitl_otp_value = "__REGENERATE__"
        state.hitl_otp_event.set()
    state.log("warning", "Operator requested OTP regeneration on VFS portal.")
    return {"regenerate_requested": True}


@app.post("/api/settings/otp-mode")
def update_otp_mode(body: OtpModeRequest) -> dict[str, Any]:
    with state.lock:
        state.manual_otp_only = bool(body.manual_otp_only)
        if state.manual_otp_only and state.hitl_otp_needed and not state.hitl_otp_value:
            # Wake any active webhook wait so it transitions straight to manual HITL without error
            state.hitl_otp_event.set()
    mode_label = "Manual OTP First (skip webhook wait)" if state.manual_otp_only else "Webhook First (with instant manual override)"
    state.log("info", f"OTP Mode set to: {mode_label}.")
    return {"manual_otp_only": state.manual_otp_only}


@app.get("/api/auth/session")
def get_auth_session() -> dict[str, Any]:
    return state.control_plane.session_info()


@app.post("/api/auth/login")
def login_staff(body: StaffLoginRequest) -> dict[str, Any]:
    if not state.control_plane.base_url:
        raise HTTPException(status_code=400, detail="ALAMIA_CONTROL_PLANE_URL is not configured.")
    ok, err_msg, raw = state.control_plane.sign_in(
        body.email,
        body.password,
        tenant_id=body.tenant_id,
        worker_name=body.worker_name,
    )
    if not ok:
        status_code = int(raw.get("http_status") or 401)
        if status_code < 400 or status_code >= 600:
            status_code = 401
        return JSONResponse(
            status_code=status_code,
            content={
                "detail": err_msg,
                "error_code": raw.get("error_code", "AUTH_FAILED"),
                "tenants": raw.get("tenants") or [],
            },
        )
    cp_status = state.control_plane.get_license_status(force_refresh=True)
    staff_name = str(raw.get("user_name") or body.email)
    tenant_name = str(raw.get("tenant_name") or raw.get("tenant_id") or "")
    state.log("info", f"Staff '{staff_name}' authenticated with Control Plane ({tenant_name}).")
    return {
        "ok": True,
        "auth": state.control_plane.session_info(),
        "control_plane": cp_status,
    }


@app.post("/api/auth/logout")
def logout_staff() -> dict[str, Any]:
    if poller.status().get("running"):
        poller.stop()
    state.control_plane.sign_out()
    state.log("info", "Operator signed out from Control Plane session.")
    return {"ok": True, "auth": state.control_plane.session_info()}


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    cp_status = state.control_plane.get_license_status()
    if cp_status.get("remote_revoked") and poller.status().get("running"):
        poller.stop()
    auth_info = state.control_plane.session_info()
    auth_locked = bool(auth_info.get("configured") and auth_info.get("auth_required"))
    clients = [] if auth_locked else _attach_fallbacks(state.store.list_clients())
    alerts = [] if auth_locked else state.alerts.list_alerts()[:15]
    unack = [a for a in alerts if not a["acknowledged"]]
    routes = discover_routes()
    with state.lock:
        vp = {}
        if state.active_route and state.active_route in routes:
            vp = routes[state.active_route]["summary"].get("verification_policy") or {}
        accounts_list = [] if auth_locked else state.accounts.list_accounts()
        active_acct_ids = {
            int(s["account_id"])
            for s in state.route_sessions.values()
            if s.get("account_id") is not None and s.get("auth_token")
        }
        for acct in accounts_list:
            acct["session_active"] = int(acct["id"]) in active_acct_ids
            acct["cdp_port"] = _cdp_port_for_account(int(acct["id"]))
        return {
            "running": state.running,
            "active_route": state.active_route,
            "active_mode": state.active_mode,
            "hitl_otp_needed": state.hitl_otp_needed,
            "manual_otp_only": state.manual_otp_only,
            "otp_status_hint": state.otp_status_hint,
            "verification_hint": vp.get("operator_hint", ""),
            "auth": auth_info,
            "control_plane": cp_status,
            "clients_count": len(clients),
            "clients": clients,
            "accounts": accounts_list,
            "poller": poller.status(),
            "circuit_breaker": state.circuit_breaker.snapshot(),
            "alerts": alerts,
            "unacknowledged_alerts_count": len(unack),
            "last_result": state.last_result,
            "logs": [] if auth_locked else state.logs[-40:],
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8088)
