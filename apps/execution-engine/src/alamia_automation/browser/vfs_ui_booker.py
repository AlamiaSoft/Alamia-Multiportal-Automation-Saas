"""Visible Playwright UI Booking Engine for VFS Global Angular Material portals.

Hybrid Architecture:
- Monitoring (`monitor`) runs via 1-second in-browser API (`CheckIsSlotAvailable`).
- Execution (`execute`) drives the actual live VFS Angular UI inside the authenticated
  Chrome tab (`Start New Booking` -> dropdowns -> fill client details -> Save -> OTP ->
  pick earliest slot -> Pay Online -> STOP directly on the live Payment Gateway screen).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

from alamia_automation.context.portal_context import AccountMaterial, PortalContext


def _to_vfs_date(raw_date: str) -> str:
    val = str(raw_date or "").strip()
    if len(val) == 10 and val[4] == "-" and val[7] == "-":
        yyyy, mm, dd = val.split("-")
        return f"{dd}/{mm}/{yyyy}"
    return val


class VFSUiBooker:
    """Drives VFS Global's live Angular Material booking wizard up to the Payment Gateway."""

    def __init__(
        self,
        context: PortalContext,
        account: AccountMaterial,
        *,
        otp_resolver: Any | None = None,
        log_fn: Callable[[str, str], None] | None = None,
    ) -> None:
        self.context = context
        self.account = account
        self.otp_resolver = otp_resolver
        self._log = log_fn or (lambda _lvl, _msg: None)

    def _select_dropdown(self, page: Any, index: int, preferred_text: str = "", *, exact: bool = False) -> bool:
        """Select an option from visible VFS Angular Material `mat-select` or standard `<select>`."""
        mat_selects = page.locator("mat-select:visible")
        if mat_selects.count() > index:
            sel = mat_selects.nth(index)
            sel.wait_for(state="visible", timeout=10000)
            sel.click()
            page.wait_for_timeout(450)
            options = page.locator("mat-option:visible")
            options.first.wait_for(state="visible", timeout=8000)
            if preferred_text:
                matcher = re.compile(rf"^\s*{re.escape(preferred_text)}\s*$", re.I) if exact else preferred_text
                matched = options.filter(has_text=matcher)
                if matched.count() > 0:
                    matched.first.click()
                    page.wait_for_timeout(500)
                    return True
            options.first.click()
            page.wait_for_timeout(500)
            return True

        # Standard HTML <select> fallback (visible elements only)
        native_selects = page.locator("select:visible")
        if native_selects.count() > index:
            sel = native_selects.nth(index)
            sel.wait_for(state="visible", timeout=8000)
            if preferred_text:
                opts = sel.locator("option").all_inner_texts()
                for opt in opts:
                    if (exact and opt.strip().lower() == preferred_text.lower()) or (
                        not exact and preferred_text.lower() in opt.lower()
                    ):
                        sel.select_option(label=opt)
                        page.wait_for_timeout(300)
                        return True
            val = sel.evaluate(
                "el => { const o = Array.from(el.options).find(x => x.value); return o ? o.value : ''; }"
            )
            if val:
                sel.select_option(value=val)
                page.wait_for_timeout(300)
                return True
        return False

    def _fill_first_visible(self, page: Any, selectors: list[str], value: str) -> bool:
        if not value:
            return False
        for css in selectors:
            loc = page.locator(css).first
            try:
                if loc.is_visible(timeout=600):
                    loc.fill(value)
                    return True
            except Exception:
                continue
        return False

    def _wait_and_click_enabled_button(self, page: Any, labels: list[str], *, timeout_sec: int = 90) -> bool:
        """Wait cleanly for a VFS pacing timer to finish and click the button the instant it enables."""
        elapsed_ms = 0
        limit_ms = timeout_sec * 1000
        logged_wait = False
        while elapsed_ms <= limit_ms:
            for label in labels:
                btn = page.get_by_role("button", name=label).first
                try:
                    if btn.is_visible(timeout=300):
                        if btn.is_enabled(timeout=300):
                            btn.click()
                            return True
                        if not logged_wait:
                            self._log("info", f"[UI-Booker] VFS countdown timer active — waiting for '{label}' button to enable...")
                            logged_wait = True
                except Exception:
                    continue
            page.wait_for_timeout(500)
            elapsed_ms += 500
        return False

    def _save_with_dynamic_vfs_timer(self, page: Any, *, max_attempts: int = 4) -> bool:
        """Click Save, dynamically parse VFS's 'Please wait N seconds' warning if shown, and retry."""
        for attempt in range(1, max_attempts + 1):
            if not self._wait_and_click_enabled_button(page, ["Save"], timeout_sec=60):
                return False
            page.wait_for_timeout(1800)

            # Check if Continue is already visible (Save succeeded!)
            cont = page.get_by_role("button", name="Continue").first
            try:
                if cont.is_visible(timeout=1200) and cont.is_enabled(timeout=500):
                    return True
            except Exception:
                pass

            # Dynamically read VFS's countdown message (e.g. "Please wait 23 seconds before saving...")
            try:
                body_text = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
            except Exception:
                body_text = ""

            match = re.search(r"wait\s+(\d+)\s+second", body_text, re.IGNORECASE)
            if match:
                wait_secs = int(match.group(1))
                padded = min(max(wait_secs + 2, 3), 90)
                self._log(
                    "info",
                    f"[UI-Booker] VFS timer requested {wait_secs}s before saving (attempt {attempt}/{max_attempts}) — waiting {padded}s...",
                )
                page.wait_for_timeout(padded * 1000)
                continue

            # No timer message and no Continue button -> genuine validation error
            return False
        return False

    def _click_button(self, page: Any, labels: list[str], *, timeout: int = 8000) -> bool:
        for label in labels:
            btn = page.get_by_role("button", name=label).first
            try:
                if btn.is_visible(timeout=timeout) and btn.is_enabled(timeout=1500):
                    btn.click()
                    return True
            except Exception:
                continue
        return False

    def execute_booking(self, page: Any, client: dict[str, Any]) -> dict[str, Any]:
        """Execute full visible VFS UI booking flow and stop cleanly at the Payment Gateway."""
        rc = self.context.route_config
        ui_labels = rc.get("ui_labels") or {}
        captured_ref: dict[str, Any] = {"reference_number": "", "payment_url": ""}

        def _on_response(response: Any) -> None:
            url = str(getattr(response, "url", ""))
            if "/appointment/schedule" in url and getattr(response, "status", 0) == 200:
                try:
                    body = response.json()
                    if isinstance(body, dict):
                        if body.get("RequestRefNo"):
                            captured_ref["reference_number"] = str(body["RequestRefNo"])
                        pay_u = body.get("paymentUrl") or body.get("PaymentUrl") or body.get("redirectUrl")
                        if pay_u:
                            captured_ref["payment_url"] = str(pay_u)
                except Exception:
                    pass

        page.on("response", _on_response)
        try:
            page.bring_to_front()
            self._log("info", f"[UI-Booker] Starting visible VFS booking for {client.get('firstname', '')} {client.get('surname', '')}...")

            # Step 1: Click 'Start New Booking' from Dashboard
            if self._click_button(page, ["Start New Booking"], timeout=6000):
                self._log("info", "[UI-Booker] Clicked 'Start New Booking'.")
                page.wait_for_timeout(1200)

            # Step 2: Select Center, Category, Sub-Category dropdowns
            center_hint = str(ui_labels.get("center_text") or client.get("location_code") or "")
            cat_hint = str(ui_labels.get("category_text") or "")
            subcat_hint = str(ui_labels.get("sub_category_text") or "")

            self._select_dropdown(page, 0, center_hint)
            self._select_dropdown(page, 1, cat_hint)
            self._select_dropdown(page, 2, subcat_hint)
            self._log("info", f"[UI-Booker] Selected Appointment Details (center='{center_hint or 'default'}'). Waiting for slot check...")
            page.wait_for_timeout(1500)

            # Verify Continue is enabled (VFS disables Continue when 0 slots are available)
            cont_btn = page.get_by_role("button", name="Continue").first
            if not cont_btn.is_visible(timeout=4000) or not cont_btn.is_enabled(timeout=2000):
                self._log("warning", "[UI-Booker] VFS UI reports no appointment slots available (Continue button disabled).")
                return {
                    "status": "FAILED",
                    "provider_code": self.context.provider_code,
                    "route_code": self.context.route_code,
                    "operation": "execute",
                    "error_code": "NO_SLOTS_AVAILABLE",
                    "message": "VFS UI reports no appointment slots currently available on Step 1.",
                    "data": {},
                }

            cont_btn.click()
            self._log("info", "[UI-Booker] Slots available on UI — advancing to Your Details form...")
            page.wait_for_timeout(1200)

            # Wait until Angular finishes rendering Your Details form before filling
            first_name_loc = page.locator(
                'input[placeholder*="first name" i], input[formcontrolname="firstName"], input[name="firstname"]'
            ).first
            first_name_loc.wait_for(state="visible", timeout=15000)

            # Step 3: Fill Applicant Details from SQLite client record (exact live VFS selectors)
            self._fill_first_visible(
                page,
                ['input[placeholder*="first name" i]', 'input[formcontrolname="firstName"]', 'input[name="firstname"]'],
                str(client.get("firstname", "")),
            )
            self._fill_first_visible(
                page,
                ['input[placeholder*="last name" i]', 'input[formcontrolname="lastName"]', 'input[name="surname"]'],
                str(client.get("surname", "")),
            )

            gender_label = "Female" if str(client.get("gender", "M")).strip().upper().startswith("F") else "Male"
            # Exact match so "Male" never matches "Female"
            self._select_dropdown(page, 0, gender_label, exact=True)

            self._fill_first_visible(
                page,
                ['input#dateOfBirth', 'input[formcontrolname="dateOfBirth"]', 'input[placeholder*="date of birth" i]', 'input[name="dateofbirth"]'],
                _to_vfs_date(str(client.get("dateofbirth", ""))),
            )
            nat_hint = "PAKISTAN" if str(client.get("nationality", "PK")).upper() in ("PK", "PAK") else str(client.get("nationality", ""))
            self._select_dropdown(page, 1, nat_hint)

            self._fill_first_visible(
                page,
                ['input[placeholder*="passport number" i]', 'input[formcontrolname="passportNumber"]', 'input[name="passportnumber"]'],
                str(client.get("passportnumber", "")),
            )
            self._fill_first_visible(
                page,
                ['input#passportExpirtyDate', 'input[formcontrolname="passportExpirtyDate"]', 'input[placeholder*="expiry" i]', 'input[name="passport_expiry"]'],
                _to_vfs_date(str(client.get("passport_expiry", ""))),
            )
            self._fill_first_visible(
                page,
                ['input[placeholder="44"]', 'input[formcontrolname="dialCode"]', 'input[placeholder*="code" i]', 'input[name="phone_prefix"]'],
                str(client.get("phone_prefix", "+92")).lstrip("+"),
            )
            self._fill_first_visible(
                page,
                ['input[placeholder="012345648382"]', 'input[formcontrolname="contactNumber"]', 'input[placeholder*="contact" i]', 'input[placeholder*="phone" i]', 'input[name="phone_number"]'],
                str(client.get("phone_number", "")),
            )
            self._fill_first_visible(
                page,
                ['input[placeholder*="email" i]', 'input[formcontrolname="emailId"]', 'input[type="email"]', 'input[name="email"]'],
                str(client.get("email", "")),
            )

            self._log("info", "[UI-Booker] Filled all applicant fields from SQLite. Clicking Save (handling dynamic VFS timer)...")
            if not self._save_with_dynamic_vfs_timer(page):
                self._log("error", "[UI-Booker] Save did not advance to Continue (check Your Details form validation in Chrome).")
                return {
                    "status": "FAILED",
                    "provider_code": self.context.provider_code,
                    "route_code": self.context.route_code,
                    "operation": "execute",
                    "error_code": "FORM_VALIDATION_FAILED",
                    "message": "Applicant Save did not advance past Your Details screen; check validation errors in Chrome.",
                    "data": {"current_url": str(page.url or "")},
                }

            # Click Continue to advance from Your Details to OTP / Book Appointment
            if not self._click_button(page, ["Continue"], timeout=8000):
                self._log("error", "[UI-Booker] Could not click Continue after Save on Your Details screen.")
                return {
                    "status": "FAILED",
                    "provider_code": self.context.provider_code,
                    "route_code": self.context.route_code,
                    "operation": "execute",
                    "error_code": "UI_ELEMENT_MISSING",
                    "message": "Continue button was not clickable after Save on Your Details screen.",
                    "data": {"current_url": str(page.url or "")},
                }
            page.wait_for_timeout(1500)

            # Step 4: Optional OTP stage (e.g. VFS Japan)
            if self.context.otp_policy.enabled:
                if self._click_button(page, ["Generate OTP", "Send OTP"], timeout=2500):
                    self._log("info", "[UI-Booker] Clicked Generate OTP. Resolving OTP via provider...")
                    requested_at = datetime.now(timezone.utc)
                    if not self.otp_resolver:
                        return {
                            "status": "ESCALATED_HITL",
                            "provider_code": self.context.provider_code,
                            "route_code": self.context.route_code,
                            "operation": "execute",
                            "error_code": "HITL_REQUIRED",
                            "message": "OTP required on VFS UI but no OTP resolver configured.",
                            "data": {},
                        }
                    otp_res = self.otp_resolver.resolve(self.account, self.context.otp_policy, requested_at=requested_at)
                    self._fill_first_visible(
                        page,
                        ['input[formcontrolname="otp"]', 'input[placeholder*="otp" i]', 'input[name="otp"]'],
                        otp_res.code,
                    )
                    self._click_button(page, ["Verify", "Continue"], timeout=4000)
                    page.wait_for_timeout(1200)

            # Step 5: Pick Earliest Available Calendar Date & Timeslot
            avail_date = page.locator(
                ".fc-daygrid-day.date-availiable, .date-availiable, td.available, button[data-slot-available='true']"
            ).first
            try:
                if avail_date.is_visible(timeout=5000):
                    avail_date.click()
                    self._log("info", "[UI-Booker] Selected earliest available appointment date.")
                    page.wait_for_timeout(1000)
            except Exception:
                pass

            slot_choice = page.locator(
                "input[type='radio'][name*='slot' i], button[data-timeslot], .slot-btn, input[type='radio']"
            ).first
            try:
                if slot_choice.is_visible(timeout=5000):
                    slot_choice.click()
                    self._log("info", "[UI-Booker] Selected earliest available timeslot.")
                    page.wait_for_timeout(600)
            except Exception:
                pass

            self._click_button(page, ["Continue"], timeout=5000)
            page.wait_for_timeout(1000)

            # Skip optional Services (VAS) page if present
            self._click_button(page, ["Continue"], timeout=2500)
            page.wait_for_timeout(800)

            # Step 6: Review & Terms -> Click Pay Online -> STOP AT PAYMENT CHECKPOINT
            checkboxes = page.locator("mat-checkbox input[type='checkbox'], input[type='checkbox']")
            for idx in range(checkboxes.count()):
                cb = checkboxes.nth(idx)
                try:
                    if cb.is_visible(timeout=400) and not cb.is_checked():
                        cb.check(force=True)
                except Exception:
                    pass

            self._log("info", "[UI-Booker] Clicking 'Pay Online' to reach live Payment Gateway...")
            self._click_button(page, ["Pay Online", "Continue to Payment", "Continue"], timeout=5000)
            page.wait_for_timeout(2000)

            current_url = str(page.url or "")
            ref_no = captured_ref["reference_number"]
            pay_url = captured_ref["payment_url"] or current_url
            is_payment_page = bool(ref_no) or any(
                marker in current_url.lower() for marker in ("/pg-component/", "/icheckout/", "/payment")
            )
            if not is_payment_page:
                self._log("error", f"[UI-Booker] Booking did not reach Payment Gateway (stopped at {current_url}).")
                return {
                    "status": "FAILED",
                    "provider_code": self.context.provider_code,
                    "route_code": self.context.route_code,
                    "operation": "execute",
                    "error_code": "PAYMENT_PAGE_NOT_REACHED",
                    "message": f"Booking did not reach Payment Gateway (current page: {current_url}).",
                    "data": {"current_url": current_url},
                }

            self._log("success", f"[UI-Booker] Parked Chrome on Payment Checkpoint (url={current_url}, ref={ref_no or 'live-page'}).")

            return {
                "status": "STOPPED_BEFORE_PAYMENT",
                "provider_code": self.context.provider_code,
                "route_code": self.context.route_code,
                "operation": "execute",
                "error_code": "HITL_REQUIRED",
                "message": f"Chrome tab parked on live VFS Payment screen (ref={ref_no or 'see browser'}).",
                "data": {
                    "reference_number": ref_no,
                    "payment_url": pay_url,
                    "ui_driven": True,
                },
            }
        finally:
            try:
                page.remove_listener("response", _on_response)
            except Exception:
                pass
