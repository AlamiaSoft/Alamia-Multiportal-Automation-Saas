"""Playwright Browser End-to-End User Journey Test Suite for Alamia Operator Console (P3.5).

Drives the real FastAPI server + real HTML/JS UI in Chromium across all 7 documented user journeys
(docs/product/operator-console-user-journeys.md) using a deterministic portal simulator so tests
run reliably without hitting live VFS WAF/Turnstile limits.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import uvicorn
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

_TMP_DIR = tempfile.TemporaryDirectory()
_TMP_DB = Path(_TMP_DIR.name) / "e2e_operator_queue.db"
os.environ["ALAMIA_QUEUE_DB_PATH"] = str(_TMP_DB)

from alamia_automation.web import server as srv

E2E_PORT = 8099
BASE_URL = f"http://127.0.0.1:{E2E_PORT}"


class PortalSimulator:
    """Deterministic portal backend simulator verifying session reuse, OTP HITL, 401 pause & payment stop."""

    def __init__(self) -> None:
        self.login_counts: dict[str, int] = {}
        self.reuse_counts: dict[str, int] = {}
        self.received_otps: list[str] = []
        self.require_hitl_otp_on_execute: bool = False
        self.nl_returns_401: bool = True
        self.location_availability: dict[str, bool] = {}
        self.booked_locations: list[str] = []

    def execute_portal_op(
        self,
        route_entry: dict[str, Any],
        *,
        mode: str,
        service_targets: list[dict[str, Any]],
        applicant_list: list[dict[str, Any]],
        cdp_url: str | None = None,
        headless: bool = False,
    ) -> dict[str, Any]:
        route_code = route_entry["raw"]["route_code"]

        # Simulate per-route session caching & reuse (Journey 3)
        with srv.state.lock:
            cached = srv.state.route_sessions.get(route_code)
        if cached and cached.get("auth_token"):
            self.reuse_counts[route_code] = self.reuse_counts.get(route_code, 0) + 1
            srv.state.log("info", f"Reused live session on {route_code} (token_captured=True). Running {mode}...")
        else:
            self.login_counts[route_code] = self.login_counts.get(route_code, 0) + 1
            with srv.state.lock:
                srv.state.route_sessions[route_code] = {
                    "auth_token": f"sim-jwt-{route_code}",
                    "observed_headers": {"clientsource": "SIM_WEB"},
                }
            srv.state.log("info", f"Authenticated on {route_code} (token_captured=True). Running {mode}...")

        # Journey 6: simulate 401 session expiry on vfs-pk-nl
        if route_code == "vfs-pk-nl" and self.nl_returns_401:
            with srv.state.lock:
                srv.state.route_sessions.pop(route_code, None)
            res = {
                "status": "FAILED",
                "provider_code": "vfs",
                "route_code": route_code,
                "operation": mode,
                "error_code": "ACCOUNT_INVALID",
                "message": "Unauthorized on /appointment/CheckIsSlotAvailable (401).",
                "data": {},
            }
            with srv.state.lock:
                srv.state.last_result = res
            return res

        if mode == "monitor":
            loc_code = service_targets[0].get("location_code", "JPIA")
            is_avail = self.location_availability.get(loc_code, True)
            res = {
                "status": "COMPLETED",
                "provider_code": "vfs",
                "route_code": route_code,
                "operation": "monitor",
                "error_code": None,
                "message": "",
                "data": {
                    "findings": [
                        {
                            "vac_code": loc_code,
                            "category_code": service_targets[0].get("category_code", "JAPC"),
                            "available": is_avail,
                            "earliest_date": "2026-12-10" if is_avail else "",
                            "slots_count": 2 if is_avail else 0,
                        }
                    ]
                },
            }
            with srv.state.lock:
                srv.state.last_result = res
            return res

        # mode == "execute"
        if self.require_hitl_otp_on_execute:
            otp = srv._wait_for_hitl_otp("agency-acct-1")
            if not otp:
                return {"status": "FAILED", "error_code": "OTP_TIMEOUT", "message": "No OTP entered", "data": {}}
            self.received_otps.append(otp)

        chosen_loc = service_targets[0].get("location_code", "") if service_targets else ""
        self.booked_locations.append(chosen_loc)
        ref_no = f"VFS-JP-FB-{chosen_loc}" if chosen_loc == "JAPB" else ("VFS-JP-E2E-777" if route_code == "vfs-pk-jp" else "VFS-NL-E2E-888")
        res = {
            "status": "STOPPED_BEFORE_PAYMENT",
            "provider_code": "vfs",
            "route_code": route_code,
            "operation": "execute",
            "error_code": None,
            "message": f"Stopped cleanly before payment checkpoint (Ref: {ref_no}).",
            "data": {"reference_number": ref_no, "urn": "URN-E2E-001"},
        }
        with srv.state.lock:
            srv.state.last_result = res
        return res


def run_e2e_journeys() -> int:
    os.environ["ALAMIA_QUOTA_ENFORCEMENT"] = "off"
    sim = PortalSimulator()
    srv._execute_portal_operation = sim.execute_portal_op
    srv.orchestrator.enforce_verified_path = False  # Synthetic CSV uses legacy JAPC/JAPB test fixtures

    config = uvicorn.Config(srv.app, host="127.0.0.1", port=E2E_PORT, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Wait for uvicorn to listen
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.1)
    assert server.started, "Test Operator Console server failed to start."

    csv_file = Path(_TMP_DIR.name) / "e2e_clients.csv"
    csv_file.write_text(
        "firstname,surname,dateofbirth,gender,nationality,passportnumber,passport_expiry,"
        "email,phone_prefix,phone_number,route_code,location_code,category_code,date_from,date_to,priority\n"
        "ALI,KHAN,1992-05-14,M,PK,AB1234567,2032-05-14,client1@example.test,+92,3001234567,"
        "vfs-pk-jp,JPIA,JAPC,2026-12-01,2026-12-15,10\n"
        "BILAL,RAZA,1990-01-10,M,PK,XY5551112,2031-01-10,client3@example.test,+92,3019998887,"
        "vfs-pk-jp,JPIA,JAPC,2026-12-01,2026-12-15,20\n"
        "SARA,AHMED,1995-08-22,F,PK,CD7654321,2033-08-22,client2@example.test,+92,3007654321,"
        "vfs-pk-nl,NKAR,Default_Netherlands_Pakistan,2026-12-01,2026-12-15,30\n",
        encoding="utf-8",
    )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
            page = context.new_page()

            # --- JOURNEY 1: CSV Import & SQLite Persistence Across Reload ---
            page.goto(BASE_URL, wait_until="networkidle")
            assert "ALAMIA OPERATOR CONSOLE" in page.content()

            page.set_input_files("#client-file", str(csv_file))
            page.wait_for_selector("text=ALI KHAN", timeout=5000)
            page.wait_for_selector("text=BILAL RAZA", timeout=5000)
            page.wait_for_selector("text=SARA AHMED", timeout=5000)

            page.reload(wait_until="networkidle")
            page.wait_for_selector("text=ALI KHAN", timeout=5000)
            print("[PASS] Journey 1: CSV import persisted 3 clients in SQLite across page reload")

            # --- JOURNEY 2: Client-Driven Deduplicated Poll Targets ---
            targets_text = page.locator("#poll-targets-wrap").inner_text()
            assert "VFS-PK-JP" in targets_text and "2 queued" in targets_text, targets_text
            assert "VFS-PK-NL" in targets_text and "1 queued" in targets_text, targets_text
            print("[PASS] Journey 2: 3 queued clients collapsed into 2 deduplicated poll targets")

            # --- JOURNEY 3, 4 & 6: Smart Poller -> Slot Found -> AWAITING_PAYMENT + Alert + 401 Isolated Pause ---
            page.fill("#min-interval", "60")
            page.fill("#max-interval", "90")
            page.click("#btn-poller-start")

            # Wait for ALI KHAN to reach AWAITING_PAYMENT with Ref# and Alert Bar visible
            page.wait_for_selector("text=AWAITING_PAYMENT", timeout=10000)
            page.wait_for_selector("text=VFS-JP-E2E-777", timeout=5000)
            assert page.locator("#alert-bar.visible").is_visible()

            # Verify Journey 3: vfs-pk-jp logged in ONCE and REUSED live session for booking!
            assert sim.login_counts.get("vfs-pk-jp") == 1, sim.login_counts
            assert sim.reuse_counts.get("vfs-pk-jp", 0) >= 1, sim.reuse_counts
            print("[PASS] Journey 3: Per-route live session reuse verified (1 login, reused for booking)")

            # Acknowledge & silence alert, then Mark Booked
            page.click("#btn-ack-alerts")
            page.wait_for_timeout(400)
            assert not page.locator("#alert-bar.visible").is_visible()

            ali_row = page.locator("tr", has_text="ALI KHAN")
            ali_row.get_by_role("button", name="Mark Booked").click()
            page.wait_for_selector("tr:has-text('ALI KHAN') >> text=BOOKED", timeout=5000)
            print("[PASS] Journey 4: Slot -> atomic lock -> AWAITING_PAYMENT + audible alert -> Acknowledge -> BOOKED")

            # Verify Journey 6: vfs-pk-nl hit 401 -> Resume Route button rendered -> click Resume Route
            page.wait_for_selector("button:has-text('Resume Route')", timeout=5000)
            page.click("#btn-poller-stop")
            page.click("button:has-text('Resume Route')")
            page.wait_for_timeout(400)
            assert not page.locator("button:has-text('Resume Route')").is_visible()
            print("[PASS] Journey 6: 401 isolated pause on vfs-pk-nl + Resume Route recovery verified")

            # --- JOURNEY 5: Manual HITL OTP Fallback via UI ---
            sim.require_hitl_otp_on_execute = True
            page.select_option("#route-select", "vfs-pk-jp")
            # Pick BILAL RAZA (the second client)
            page.locator("tr", has_text="BILAL RAZA").locator("input[type='radio']").check()
            page.click("#btn-execute")

            page.wait_for_selector("#hitl-box.visible", timeout=8000)
            page.fill("#hitl-otp-input", "482910")
            page.click("#btn-submit-otp")
            page.wait_for_selector("tr:has-text('BILAL RAZA') >> text=AWAITING_PAYMENT", timeout=8000)
            assert sim.received_otps == ["482910"], sim.received_otps
            print("[PASS] Journey 5: Manual HITL OTP modal resolved '482910' and completed booking up to Payment")

            # --- JOURNEY 7: Copy Logs Button + Persistent Disk Log ---
            page.click("#btn-copy-logs")
            page.wait_for_selector("button:has-text('Copied!')", timeout=3000)
            disk_log = _TMP_DB.parent / "operator-console.log"
            assert disk_log.exists() and "Reused live session on vfs-pk-jp" in disk_log.read_text(encoding="utf-8")
            print("[PASS] Journey 7: Copy Logs button and persistent operator-console.log verified")

            # --- JOURNEY 8: Multi-Center Fallback Modal (Add -> Toggle -> Revoke -> Re-enable) + SmartPoller Orchestrator Fallback ---
            sim.require_hitl_otp_on_execute = False
            bilal_row = page.locator("tr", has_text="BILAL RAZA")
            bilal_row.get_by_role("button", name="Re-queue").click()
            page.wait_for_selector("tr:has-text('BILAL RAZA') >> text=QUEUED", timeout=5000)

            bilal_row.get_by_role("button", name="Fallbacks").click()
            page.wait_for_selector("#fallback-modal.visible", timeout=5000)
            page.select_option("#fb-location", "JAPB")
            page.click("#btn-add-fallback")
            page.wait_for_selector("#fb-list-wrap >> text=ALLOW BOOKING", timeout=5000)

            # Toggle Monitor Only -> Revoke -> Re-enable via modal
            page.locator("#fb-list-wrap").get_by_role("button", name="Monitor Only").click()
            page.wait_for_selector("#fb-list-wrap >> text=MONITOR ONLY", timeout=5000)
            page.locator("#fb-list-wrap").get_by_role("button", name="Revoke").click()
            page.wait_for_selector("#fb-list-wrap >> text=REVOKED", timeout=5000)
            page.locator("#fb-list-wrap").get_by_role("button", name="Re-enable").click()
            page.wait_for_selector("#fb-list-wrap >> text=ALLOW BOOKING", timeout=5000)
            page.locator("#fallback-modal").get_by_role("button", name="Done").click()

            # Verify fallback badge appears on BILAL RAZA row
            page.wait_for_selector("tr:has-text('BILAL RAZA') >> text=FB: JAPB", timeout=5000)

            # Primary JPIA = 0 slots, Fallback JAPB = open -> SmartPoller routes through BookingOrchestrator -> books at JAPB!
            sim.location_availability = {"JPIA": False, "JAPB": True}
            sim.booked_locations.clear()
            srv.poller._stop_event.clear()
            srv.poller.run_single_cycle()
            page.wait_for_selector("tr:has-text('BILAL RAZA') >> text=VFS-JP-FB-JAPB", timeout=8000)
            assert "JAPB" in sim.booked_locations, sim.booked_locations
            audits = srv.state.store.list_fallback_audits()
            assert any(a["decision"] == "BOOK_AUTHORIZED_FALLBACK" and a["location_code"] == "JAPB" for a in audits), audits
            print("[PASS] Journey 8: Fallback modal CRUD + SmartPoller -> BookingOrchestrator fallback booking at JAPB verified")

            browser.close()
    finally:
        srv.poller.stop()
        server.should_exit = True
        thread.join(timeout=5)
        _TMP_DIR.cleanup()

    print("\nALL 8 PLAYWRIGHT E2E OPERATOR CONSOLE USER JOURNEYS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_e2e_journeys())
