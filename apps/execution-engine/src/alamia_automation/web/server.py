"""Lightweight local Staff-Facing Operator Console (FastAPI).

Wraps the live-verified AdapterRegistry, TaskExecutor, LiveBrowserSession,
and CSV/JSON client loader behind a zero-CLI web UI for agency staff.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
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
from alamia_automation.browser.session_boot import LiveBrowserSession
from alamia_automation.cli.client_loader import load_clients
from alamia_automation.cli.run_portal import load_local_env
from alamia_automation.context.portal_context import AccountMaterial, PortalContext
from alamia_automation.registry.adapter_registry import AdapterRegistry
from alamia_automation.runtime.executor import TaskExecutor
from alamia_automation.security.otp_provider import (
    CompositeOtpResolver,
    ManualHitlOtpProvider,
    WebhookOtpProvider,
)
from alamia_automation.security.webhook_otp_client import build_webhook_otp_fetcher
from adapters.register import register_visa_domain_adapters

STATIC_DIR = Path(__file__).resolve().parent / "static"
ROUTES_GLOB_ROOT = REPO_ROOT / "domains"

app = FastAPI(title="Alamia Operator Console", version="0.1.0")


class RunRequest(BaseModel):
    route_code: str
    mode: str = "monitor"  # monitor | execute
    client_index: int | None = None
    cdp_url: str | None = None
    headless: bool = False


class HitlOtpSubmission(BaseModel):
    otp_code: str


class ConsoleState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.clients: list[dict[str, Any]] = []
        self.running: bool = False
        self.active_route: str | None = None
        self.active_mode: str | None = None
        self.last_result: dict[str, Any] | None = None
        self.logs: list[dict[str, str]] = []
        self.hitl_otp_needed: bool = False
        self.hitl_otp_event = threading.Event()
        self.hitl_otp_value: str | None = None

    def log(self, level: str, message: str) -> None:
        with self.lock:
            self.logs.append({
                "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                "level": level,
                "message": message,
            })
            if len(self.logs) > 100:
                self.logs = self.logs[-100:]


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
                },
            }
        except Exception:
            continue
    return routes


def _wait_for_hitl_otp(account_id: str) -> str | None:
    with state.lock:
        state.hitl_otp_needed = True
        state.hitl_otp_value = None
        state.hitl_otp_event.clear()
    state.log("warning", f"Waiting for operator to enter OTP for {account_id} in Operator Console...")
    signaled = state.hitl_otp_event.wait(timeout=120)
    with state.lock:
        state.hitl_otp_needed = False
        val = state.hitl_otp_value
        state.hitl_otp_value = None
    return val if signaled and val else None


def _run_worker_job(route_entry: dict[str, Any], req: RunRequest) -> None:
    try:
        load_local_env(REPO_ROOT / "apps" / "execution-engine" / ".env")
        context = PortalContext.from_dict(route_entry["raw"])
        registry = AdapterRegistry()
        register_visa_domain_adapters(registry)

        account = AccountMaterial(
            account_id=os.getenv("VFS_PORTAL_ACCOUNT_ID", "agency-acct-1"),
            username=os.getenv("VFS_PORTAL_USERNAME", ""),
            password=os.getenv("VFS_PORTAL_PASSWORD", ""),
            proxy_string=os.getenv("VFS_PROXY_STRING") or None,
            otp_auto_retrieval_consented=os.getenv("VFS_OTP_AUTO_RETRIEVAL_CONSENTED", "true").lower() in ("true", "1", "yes"),
        )

        providers = []
        webhook_url = os.getenv("OTP_WEBHOOK_POLL_URL")
        if webhook_url:
            providers.append(
                WebhookOtpProvider(
                    build_webhook_otp_fetcher(
                        webhook_url,
                        api_token=os.getenv("OTP_WEBHOOK_API_TOKEN") or None,
                        timeout_seconds=45,
                    )
                )
            )
        providers.append(ManualHitlOtpProvider(_wait_for_hitl_otp))
        resolver = CompositeOtpResolver(providers)
        executor = TaskExecutor(registry=registry, otp_resolver=resolver)

        with state.lock:
            selected_clients = list(state.clients)
        chosen_client = (
            selected_clients[req.client_index]
            if req.client_index is not None and 0 <= req.client_index < len(selected_clients)
            else (selected_clients[0] if selected_clients else {})
        )

        vac_codes = context.route_config.get("vac_codes") or []
        default_cat = context.route_config.get("default_category_code", "")
        if chosen_client.get("location_code"):
            targets = [{
                "service_code": f"{chosen_client['location_code']}:{chosen_client.get('category_code') or default_cat}",
                "location_code": chosen_client["location_code"],
                "category_code": chosen_client.get("category_code") or default_cat,
                "date_from": chosen_client.get("date_from", ""),
                "date_to": chosen_client.get("date_to", ""),
            }]
        elif vac_codes:
            targets = [{"service_code": f"{v}:{default_cat}", "location_code": v, "category_code": default_cat} for v in vac_codes]
        else:
            targets = [{"service_code": "default"}]

        task = {
            "operation": req.mode,
            "stop_before_payment": True,
            "service_targets": targets,
            "applicant_list": [chosen_client] if chosen_client else [],
        }

        cdp_target = (req.cdp_url or "").strip() or None
        if not cdp_target:
            import socket
            try:
                with socket.create_connection(("127.0.0.1", 9222), timeout=0.4):
                    cdp_target = "http://127.0.0.1:9222"
                    state.log("info", "Auto-detected Chrome CDP on http://127.0.0.1:9222.")
            except OSError:
                cdp_target = None

        state.log("info", f"Opening {context.base_url}/login in browser for {context.route_code}...")
        with LiveBrowserSession(
            context,
            account,
            headless=req.headless,
            cdp_url=cdp_target,
            keep_tab_open=True,
        ) as session:
            state.log("info", f"Authenticated on {context.route_code} (token_captured={bool(session.auth_token)}). Running {req.mode}...")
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

        res_dict = {
            "status": result.status,
            "provider_code": result.provider_code,
            "route_code": result.route_code,
            "operation": result.operation,
            "error_code": result.error_code,
            "message": result.message,
            "data": result.data,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        with state.lock:
            state.last_result = res_dict
        state.log("success" if result.status in ("COMPLETED", "STOPPED_BEFORE_PAYMENT") else "error", f"Run finished: {result.status} {result.message}")
    except Exception as exc:
        with state.lock:
            state.last_result = {"status": "FAILED", "error_code": "RUNTIME_ERROR", "message": str(exc)}
        state.log("error", f"Run failed: {exc}")
    finally:
        with state.lock:
            state.running = False
            state.hitl_otp_needed = False


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/routes")
def get_routes() -> dict[str, Any]:
    routes = discover_routes()
    return {"routes": [r["summary"] for r in routes.values()]}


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

    with state.lock:
        state.clients = loaded
    state.log("info", f"Loaded {len(loaded)} validated client record(s) from {file.filename}.")
    return {"count": len(loaded), "clients": loaded}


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
        if req.mode == "execute" and not state.clients:
            raise HTTPException(status_code=400, detail="Upload a clients.csv or clients.json file before running Assisted Booking.")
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


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    with state.lock:
        return {
            "running": state.running,
            "active_route": state.active_route,
            "active_mode": state.active_mode,
            "hitl_otp_needed": state.hitl_otp_needed,
            "clients_count": len(state.clients),
            "clients": state.clients,
            "last_result": state.last_result,
            "logs": state.logs[-40:],
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8088)
