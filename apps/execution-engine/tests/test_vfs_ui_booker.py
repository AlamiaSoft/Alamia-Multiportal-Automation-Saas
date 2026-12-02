"""Playwright E2E test verifying VFSUiBooker drives the VFS wizard from Start New Booking to Payment."""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

from alamia_automation.browser.vfs_ui_booker import VFSUiBooker
from alamia_automation.context.portal_context import AccountMaterial, PortalContext

MOCK_VFS_HTML = """<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Mock VFS Global</title></head>
<body>
  <div id="step-conf" style="display:none;">
    <select id="lang-select"><option>English</option></select>
    <h2>Booking Confirmation / Payment Cancelled</h2>
  </div>
  <div id="step-dash">
    <button id="btn-start" onclick="go('step-1')">Start New Booking</button>
  </div>

  <div id="step-1" style="display:none;">
    <select id="sel-center" onchange="checkSlots()">
      <option value="">Select Center</option>
      <option value="NKAR">Netherlands Karachi</option>
    </select>
    <select id="sel-cat" onchange="checkSlots()">
      <option value="">Select Category</option>
      <option value="Default_Netherlands_Pakistan">Schengen Visa</option>
    </select>
    <select id="sel-sub" onchange="checkSlots()">
      <option value="">Select Sub Category</option>
      <option value="TOUR">Tourism</option>
    </select>
    <button id="btn-s1-cont" disabled onclick="go('step-2')">Continue</button>
  </div>

  <div id="step-2" style="display:none;">
    <input formcontrolname="firstName" placeholder="First Name" />
    <input formcontrolname="lastName" placeholder="Last Name" />
    <select formcontrolname="gender"><option value="">Gender</option><option value="1">Male</option><option value="2">Female</option></select>
    <input formcontrolname="dateOfBirth" placeholder="Date of Birth" />
    <select formcontrolname="nationality"><option value="">Nat</option><option value="PAK">PAKISTAN</option></select>
    <input formcontrolname="passportNumber" placeholder="Passport Number" />
    <input formcontrolname="passportExpirtyDate" placeholder="Passport Expiry" />
    <input formcontrolname="dialCode" placeholder="Code" />
    <input formcontrolname="contactNumber" placeholder="Contact" />
    <input formcontrolname="emailId" type="email" placeholder="Email" />
    <input id="extra-req-field" name="sponsor_id" placeholder="Sponsor Permit Number" style="display:none;" />
    <button onclick="saveApplicant()">Save</button>
    <button id="btn-s2-cont" style="display:none;" onclick="afterSummary()">Continue</button>
  </div>

  <div id="step-otp" style="display:none;">
    <button onclick="document.getElementById('otp-entry').style.display='inline-block'">Generate OTP</button>
    <div id="otp-entry" style="display:none;">
      <input name="otp" placeholder="Enter OTP" />
      <button onclick="document.getElementById('btn-otp-cont').disabled=false">Verify</button>
    </div>
    <button id="btn-otp-cont" disabled onclick="go('step-3')">Continue</button>
  </div>

  <div id="step-3" style="display:none;">
    <button data-slot-available="true" onclick="document.getElementById('STRadio1').style.display='inline-block'">2026-12-10</button>
    <input id="mat-radio-5-input" type="radio" name="mat-radio-group-3" checked />
    <input id="STRadio1" type="radio" name="SlotRadio" style="display:none;" onclick="document.getElementById('btn-s3-cont').disabled=false" />
    <button id="btn-s3-cont" disabled onclick="afterSlots()">Continue</button>
  </div>

  <div id="step-services" style="display:none;">
    <button onclick="goServicesToReview()">Continue</button>
  </div>

  <div id="step-4" style="display:none;">
    <input type="checkbox" id="tnc1" onchange="checkTnc()" /> Accept Terms
    <input type="checkbox" id="tnc2" onchange="checkTnc()" /> Accept Privacy Policy
    <button id="btn-pay" disabled onclick="payOnline()">Pay Online</button>
  </div>

  <div id="step-pay" style="display:none;">
    <h1>VFS PAYMENT GATEWAY</h1>
  </div>

  <script>
    window.__savedApplicant = null;
    const PARAMS = new URLSearchParams(window.location.search);
    const SLOTS_OPEN = PARAMS.get("slots") !== "0";
    const INJECT_OTP = PARAMS.get("otp") === "1";
    const INJECT_SERVICES = PARAMS.get("services") === "1";
    const INJECT_UNMAPPED = PARAMS.get("unmapped") === "1";
    if (INJECT_UNMAPPED) {
      const f = document.getElementById("extra-req-field");
      f.style.display = "inline-block";
      f.required = true;
    }
    function go(id) {
      ["step-conf","step-dash","step-1","step-2","step-otp","step-3","step-services","step-4","step-pay"].forEach(x => {
        document.getElementById(x).style.display = (x === id) ? "block" : "none";
      });
    }
    if (window.location.pathname.includes("/confirmation")) {
      go("step-conf");
    }
    function afterSummary() {
      go(INJECT_OTP ? "step-otp" : "step-3");
    }
    function afterSlots() {
      if (INJECT_SERVICES) {
        history.pushState({}, "", "/pak/en/nld/services");
        go("step-services");
      } else {
        go("step-4");
      }
    }
    function goServicesToReview() {
      history.pushState({}, "", "/pak/en/nld/review-pay");
      go("step-4");
    }
    function checkSlots() {
      const ok = SLOTS_OPEN && document.getElementById("sel-center").value && document.getElementById("sel-cat").value && document.getElementById("sel-sub").value;
      document.getElementById("btn-s1-cont").disabled = !ok;
    }
    function saveApplicant() {
      window.__savedApplicant = {
        firstName: document.querySelector('[formcontrolname="firstName"]').value,
        lastName: document.querySelector('[formcontrolname="lastName"]').value,
        dateOfBirth: document.querySelector('[formcontrolname="dateOfBirth"]').value,
        passportNumber: document.querySelector('[formcontrolname="passportNumber"]').value,
        passportExpirtyDate: document.querySelector('[formcontrolname="passportExpirtyDate"]').value,
        emailId: document.querySelector('[formcontrolname="emailId"]').value,
      };
      document.getElementById("btn-s2-cont").style.display = "inline-block";
    }
    function checkTnc() {
      document.getElementById("btn-pay").disabled = !(document.getElementById("tnc1").checked && document.getElementById("tnc2").checked);
    }
    async function payOnline() {
      await fetch("/appointment/schedule", { method: "POST", body: "{}" });
      history.pushState({}, "", "/PG-Component/Payment/PXP");
      go("step-pay");
    }
  </script>
</body>
</html>"""


class _MockVfsHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_GET(self) -> None:
        body = MOCK_VFS_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        payload = json.dumps({"RequestRefNo": "VFS-UI-NL-900", "IsPaymentRequired": True}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def run_tests() -> int:
    server = HTTPServer(("127.0.0.1", 0), _MockVfsHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    nl_raw = json.loads((REPO_ROOT / "domains" / "visa-appointments" / "routes" / "vfs-netherlands" / "route.json").read_text(encoding="utf-8"))
    context = PortalContext.from_dict(nl_raw)
    account = AccountMaterial(account_id="acct-1", username="agent@example.test", password="secret")
    client = {
        "firstname": "SARA",
        "surname": "AHMED",
        "gender": "F",
        "dateofbirth": "1995-08-22",
        "nationality": "PK",
        "passportnumber": "CD7654321",
        "passport_expiry": "2033-08-22",
        "phone_prefix": "+92",
        "phone_number": "3007654321",
        "email": "client2@example.test",
        "location_code": "NKAR",
        "category_code": "Default_Netherlands_Pakistan",
        "sub_category_code": "TR",
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            # 1. Full happy path: Start New Booking -> fill all fields -> Save -> Slot -> Pay Online -> STOP
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1", wait_until="domcontentloaded")
            booker = VFSUiBooker(context, account)
            res = booker.execute_booking(page, client)
            assert res["status"] == "STOPPED_BEFORE_PAYMENT", res
            assert res["data"]["reference_number"] == "VFS-UI-NL-900", res
            assert "/PG-Component/Payment/PXP" in page.url, page.url

            saved = page.evaluate("() => window.__savedApplicant")
            assert saved["firstName"] == "SARA" and saved["lastName"] == "AHMED"
            assert saved["dateOfBirth"] == "22/08/1995" and saved["passportExpirtyDate"] == "22/08/2033"
            assert saved["passportNumber"] == "CD7654321"
            print("[PASS] VFSUiBooker completed full wizard, formatted DD/MM/YYYY, captured Ref#, and stopped on Payment Gateway")

            # 2. Closed slots path: Continue button disabled -> clean NO_SLOTS_AVAILABLE
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=0", wait_until="domcontentloaded")
            res_closed = booker.execute_booking(page, client)
            assert res_closed["status"] == "FAILED" and res_closed["error_code"] == "NO_SLOTS_AVAILABLE", res_closed
            print("[PASS] VFSUiBooker cleanly detected disabled Continue button (NO_SLOTS_AVAILABLE)")

            # 3. Strict catalog matching: requesting a non-existent category fails with CATALOG_OPTION_NOT_FOUND
            wrong_cat_client = dict(client, category_code="LONG_STAY_WORK_ONLY")
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1", wait_until="domcontentloaded")
            res_mismatch = booker.execute_booking(page, wrong_cat_client)
            assert res_mismatch["status"] == "FAILED" and res_mismatch["error_code"] == "CATALOG_OPTION_NOT_FOUND", res_mismatch
            print("[PASS] VFSUiBooker strictly rejected mismatched category with CATALOG_OPTION_NOT_FOUND")

            # 4. Strict no-guessing: blank sub_category_code when 3rd dropdown exists fails with CLIENT_SUBCATEGORY_REQUIRED
            blank_sub_client = dict(client, sub_category_code="")
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1", wait_until="domcontentloaded")
            res_blank_sub = booker.execute_booking(page, blank_sub_client)
            assert res_blank_sub["status"] == "FAILED" and res_blank_sub["error_code"] == "CLIENT_SUBCATEGORY_REQUIRED", res_blank_sub
            print("[PASS] VFSUiBooker refused to guess blank sub_category_code (CLIENT_SUBCATEGORY_REQUIRED)")

            # 5. Layer-2 Path Verification Guard: enforce_verified_path=True blocks non-bookable path cleanly
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1", wait_until="domcontentloaded")
            res_unverified = booker.execute_booking(page, client, enforce_verified_path=True)
            assert res_unverified["status"] == "FAILED" and res_unverified["error_code"] == "PATH_NOT_VERIFIED", res_unverified
            print("[PASS] VFSUiBooker enforce_verified_path=True blocked unverified path with PATH_NOT_VERIFIED")

            # 6. Adaptive State Machine: handles unexpected OTP + /services dynamically & records drift telemetry
            class _FakeOtpRes:
                def __init__(self, code: str) -> None:
                    self.code = code

            class _FakeOtpResolver:
                def resolve(self, _acct: Any, _pol: Any, **_kw: Any) -> _FakeOtpRes:
                    return _FakeOtpRes("123456")

            adaptive_booker = VFSUiBooker(context, account, otp_resolver=_FakeOtpResolver())
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1&otp=1&services=1", wait_until="domcontentloaded")
            res_adapt = adaptive_booker.execute_booking(page, client)
            assert res_adapt["status"] == "STOPPED_BEFORE_PAYMENT", res_adapt
            assert "OTP_GATE" in res_adapt["data"]["screens_visited"], res_adapt["data"]
            assert "VAS_SERVICES" in res_adapt["data"]["screens_visited"], res_adapt["data"]
            assert any(d["observed"] == "OTP_GATE" for d in res_adapt["data"]["drift_events"]), res_adapt["data"]
            print("[PASS] Adaptive state machine handled unexpected OTP + VAS_SERVICES dynamically & logged drift")

            # 7. Unmapped Required Field Safety Guard: escalates instead of blind form submission
            page.goto(f"http://127.0.0.1:{port}/dashboard?slots=1&unmapped=1", wait_until="domcontentloaded")
            res_unmapped = booker.execute_booking(page, client)
            assert res_unmapped["status"] == "ESCALATED_HITL" and res_unmapped["error_code"] == "UNMAPPED_REQUIRED_FIELD", res_unmapped
            assert "sponsor_id" in res_unmapped["message"], res_unmapped
            print("[PASS] State machine refused blind submission on unmapped required field (ESCALATED_HITL)")

            # 8. Post-payment /confirmation page with global language selector recovers cleanly to /dashboard
            page.goto(f"http://127.0.0.1:{port}/confirmation?PaymentStatus=False&RequestRefNo=1051326367", wait_until="domcontentloaded")
            res_conf = booker.execute_booking(page, client)
            assert res_conf["status"] == "STOPPED_BEFORE_PAYMENT", res_conf
            assert res_conf["data"]["screens_visited"][0] == "CONFIRMATION", res_conf["data"]
            assert "APPOINTMENT_DETAILS" in res_conf["data"]["screens_visited"], res_conf["data"]
            print("[PASS] Leftover /confirmation tab with header language dropdown recovered to /dashboard cleanly")

            browser.close()
    finally:
        server.shutdown()

    print("\nALL VFS UI BOOKER PLAYWRIGHT TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
