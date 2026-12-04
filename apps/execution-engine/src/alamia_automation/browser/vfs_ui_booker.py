"""Playbook-Driven, Country-Agnostic Playwright UI Booking Engine for VFS Global portals.

Architecture:
- ONE shared `VFSUiBooker` serves all VFS countries (Japan, Netherlands, Austria, etc.).
- Step sequence is read dynamically from `route_config.workflow_steps` (the executable
  counterpart to `domains/visa-appointments/docs/country-workflows/*.md`).
- Dropdown selections (Center -> Appointment Category -> Sub-Category) are strictly driven
  by the client record + `route_config.catalog` (failing cleanly with CATALOG_OPTION_NOT_FOUND
  if an explicitly requested category/sub-category is missing).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable

from alamia_automation.context.portal_context import AccountMaterial, PortalContext

DEFAULT_VFS_WORKFLOW_STEPS = [
    "start_new_booking",
    "select_appointment_details",
    "fill_and_save_applicants",
    "summary_continue",
    "verify_otp",
    "select_date_and_slot",
    "skip_services",
    "review_and_pay_online",
]


def _to_vfs_date(raw_date: str) -> str:
    val = str(raw_date or "").strip()
    if len(val) == 10 and val[4] == "-" and val[7] == "-":
        yyyy, mm, dd = val.split("-")
        return f"{dd}/{mm}/{yyyy}"
    return val


def resolve_appointment_path(
    route_config: dict[str, Any],
    location_code: str,
    category_code: str,
    sub_category_code: str = "",
) -> dict[str, Any] | None:
    """Look up an explicit Layer-2 appointment_paths[] entry for (center, category, sub_category)."""
    paths = route_config.get("appointment_paths") or []
    if not paths:
        return None
    loc = str(location_code or "").strip().lower()
    cat = str(category_code or "").strip().lower()
    sub = str(sub_category_code or "").strip().lower()
    for p in paths:
        if not isinstance(p, dict):
            continue
        p_loc = str(p.get("center_code") or "").strip().lower()
        p_cat = str(p.get("appointment_type_code") or "").strip().lower()
        p_sub = str(p.get("sub_type_code") or "").strip().lower()
        if p_loc == loc and p_cat == cat and p_sub == sub:
            return p
    # Check center-level PENDING placeholder if exact path wasn't listed
    for p in paths:
        if (
            isinstance(p, dict)
            and str(p.get("center_code") or "").strip().lower() == loc
            and str(p.get("status") or "").upper() == "PENDING"
        ):
            return p
    return None


def resolve_sub_type_policy(
    route_config: dict[str, Any],
    location_code: str,
    category_code: str,
) -> str:
    """Return 'none', 'optional', 'required', or 'unknown' from Layer-1 catalog."""
    centers = (route_config.get("catalog") or {}).get("centers") or []
    loc = str(location_code or "").strip().lower()
    cat = str(category_code or "").strip().lower()
    for c in centers:
        if str(c.get("code") or "").strip().lower() == loc:
            for item in c.get("categories") or []:
                if str(item.get("code") or "").strip().lower() == cat:
                    policy = str(item.get("sub_type_policy") or "").strip().lower()
                    if policy:
                        return policy
                    return "required" if (item.get("subcategories") or []) else "none"
    return "unknown"


class VFSUiBooker:
    """Country-agnostic Playwright VFS wizard runner driven by route.json playbooks."""

    def __init__(
        self,
        context: PortalContext,
        account: AccountMaterial,
        *,
        otp_resolver: Any | None = None,
        payment_card_provider: Callable[[], dict[str, Any] | None] | None = None,
        payment_otp_fetcher: Callable[[dict[str, Any]], str | None] | None = None,
        log_fn: Callable[[str, str], None] | None = None,
    ) -> None:
        self.context = context
        self.account = account
        self.otp_resolver = otp_resolver
        self.payment_card_provider = payment_card_provider
        self.payment_otp_fetcher = payment_otp_fetcher
        self._log = log_fn or (lambda _lvl, _msg: None)

    @staticmethod
    def _match_catalog_item(items: list[dict[str, Any]], query: str) -> dict[str, Any] | None:
        q = query.strip().lower()
        if not q:
            return None
        # Pass 1: exact code or exact name match (prevents short codes like 'TR' matching 'airport transit')
        for item in items:
            if str(item.get("code") or "").strip().lower() == q or str(item.get("name") or "").strip().lower() == q:
                return item
        # Pass 2: substring match only for descriptive queries (>= 4 chars)
        if len(q) >= 4:
            for item in items:
                if q in str(item.get("name") or "").strip().lower():
                    return item
        return None

    def _resolve_catalog_labels(self, client: dict[str, Any]) -> tuple[str, str, str]:
        """Resolve client (location_code, category_code, sub_category_code) to dropdown labels via route catalog."""
        rc = self.context.route_config
        catalog = rc.get("catalog") or {}
        centers = catalog.get("centers") or []
        ui_labels = rc.get("ui_labels") or {}

        loc_code = str(client.get("location_code") or "").strip()
        cat_code = str(client.get("category_code") or "").strip()
        sub_code = str(client.get("sub_category_code") or "").strip()

        center_label = loc_code or str(ui_labels.get("center_text") or "")
        cat_label = cat_code or str(ui_labels.get("category_text") or "")
        sub_label = sub_code or str(ui_labels.get("sub_category_text") or "")

        matched_center = self._match_catalog_item(centers, loc_code)
        if matched_center:
            center_label = str(matched_center.get("name") or center_label)
            matched_cat = self._match_catalog_item(matched_center.get("categories") or [], cat_code)
            if matched_cat:
                cat_label = str(matched_cat.get("name") or cat_label)
                matched_sub = self._match_catalog_item(matched_cat.get("subcategories") or [], sub_code)
                if matched_sub:
                    sub_label = str(matched_sub.get("name") or sub_label)

        return center_label, cat_label, sub_label

    @staticmethod
    def _norm_label(text: str) -> str:
        return re.sub(r"[\s,\-_/]+", " ", str(text or "").strip().lower()).strip()

    def _select_dropdown(
        self,
        page: Any,
        index: int,
        preferred_text: str = "",
        *,
        exact: bool = False,
        strict: bool = True,
    ) -> bool:
        """Select an option from visible VFS Angular Material `mat-select` or standard `<select>`.

        Strict by default: refuses to guess or fall back to an arbitrary first option when
        preferred_text is missing or unmatched.
        """
        norm_pref = self._norm_label(preferred_text)
        if not norm_pref and strict:
            return False

        mat_selects = page.locator("mat-select:visible")
        if mat_selects.count() > index:
            sel = mat_selects.nth(index)
            sel.wait_for(state="visible", timeout=10000)
            sel.click()
            page.wait_for_timeout(450)
            options = page.locator("mat-option:visible")
            options.first.wait_for(state="visible", timeout=8000)
            if preferred_text:
                count = options.count()
                for i in range(count):
                    opt = options.nth(i)
                    opt_norm = self._norm_label(opt.inner_text())
                    if (exact and opt_norm == norm_pref) or (not exact and norm_pref in opt_norm):
                        opt.click()
                        page.wait_for_timeout(500)
                        return True
                if strict:
                    page.keyboard.press("Escape")
                    return False
            options.first.click()
            page.wait_for_timeout(500)
            return True

        native_selects = page.locator("select:visible")
        if native_selects.count() > index:
            sel = native_selects.nth(index)
            sel.wait_for(state="visible", timeout=8000)
            if preferred_text:
                opts = sel.locator("option").all_inner_texts()
                for opt in opts:
                    opt_norm = self._norm_label(opt)
                    if (exact and opt_norm == norm_pref) or (not exact and norm_pref in opt_norm):
                        sel.select_option(label=opt)
                        page.wait_for_timeout(300)
                        return True
                if strict:
                    return False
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
                            self._log("info", f"[UI-Booker] Waiting for '{label}' button to enable...")
                            logged_wait = True
                except Exception:
                    continue
            page.wait_for_timeout(500)
            elapsed_ms += 500
        return False

    def _save_with_dynamic_vfs_timer(self, page: Any, *, max_attempts: int = 4) -> bool:
        for attempt in range(1, max_attempts + 1):
            if not self._wait_and_click_enabled_button(page, ["Save"], timeout_sec=60):
                return False

            wait_secs_detected: int | None = None
            for _ in range(24):  # up to 12s for /appointment/applicants + /fees -> Your Details Summary / OTP
                page.wait_for_timeout(500)
                if self._any_visible_enabled(page, ["Continue", "Generate OTP", "Send OTP", "Add another applicant"]):
                    return True
                try:
                    body_text = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
                except Exception:
                    body_text = ""
                match = re.search(r"wait\s+(\d+)\s+second", body_text, re.IGNORECASE)
                if match:
                    wait_secs_detected = int(match.group(1))
                    break

            if wait_secs_detected is not None:
                padded = min(max(wait_secs_detected + 2, 3), 90)
                self._log(
                    "info",
                    f"[UI-Booker] VFS timer requested {wait_secs_detected}s before saving (attempt {attempt}/{max_attempts}) — waiting {padded}s...",
                )
                page.wait_for_timeout(padded * 1000)
                continue
            return False
        return False

    def _any_visible(self, page: Any, selectors: list[str]) -> bool:
        for css in selectors:
            try:
                if page.locator(css).first.is_visible(timeout=150):
                    return True
            except Exception:
                continue
        return False

    def _any_visible_enabled(self, page: Any, button_labels: list[str]) -> bool:
        for label in button_labels:
            btn = page.get_by_role("button", name=label).first
            try:
                if btn.is_visible(timeout=150) and btn.is_enabled(timeout=150):
                    return True
            except Exception:
                continue
        return False

    def _any_button_visible(self, page: Any, button_labels: list[str]) -> bool:
        for label in button_labels:
            btn = page.get_by_role("button", name=label).first
            try:
                if btn.is_visible(timeout=150):
                    return True
            except Exception:
                continue
        return False

    def _wait_if_vfs_countdown_present(self, page: Any, context_label: str) -> bool:
        """Detect any visible VFS 'wait N seconds' countdown and sleep cleanly rather than hammering endpoints."""
        try:
            txt = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
        except Exception:
            return False
        match = re.search(r"wait\s+(\d+)\s+second", txt, re.IGNORECASE)
        if not match:
            return False
        secs = int(match.group(1))
        padded = min(max(secs + 2, 3), 90)
        self._log("info", f"[UI-Booker] {context_label} VFS countdown requested {secs}s — waiting {padded}s...")
        page.wait_for_timeout(padded * 1000)
        return True

    def _resolve_and_verify_otp(self, page: Any, *, max_attempts: int = 5) -> bool:
        vp = self.context.route_config.get("verification_policy") or {}
        cooldown_wait = max(int(vp.get("regenerate_cooldown_seconds", 30)) + 15, 45)
        for attempt in range(1, max_attempts + 1):
            requested_at = datetime.now(timezone.utc)
            otp_res = self.otp_resolver.resolve(self.account, self.context.otp_policy, requested_at=requested_at)

            if otp_res.code == "__REGENERATE__":
                self._log(
                    "info",
                    f"[UI-Booker] Operator requested Regenerate OTP — waiting for Regenerate/Resend button (cooldown)...",
                )
                clicked = self._wait_and_click_enabled_button(
                    page,
                    ["Regenerate OTP", "Resend OTP", "Generate OTP"],
                    timeout_sec=cooldown_wait,
                )
                if clicked:
                    self._log("success", "[UI-Booker] Clicked Regenerate OTP on VFS. Waiting for new OTP...")
                else:
                    self._log("warning", "[UI-Booker] Regenerate OTP button did not become enabled in time.")
                page.wait_for_timeout(1200)
                continue

            self._fill_first_visible(
                page,
                ['input[placeholder*="otp" i]', 'input[formcontrolname="otp"]', 'input[name="otp"]'],
                otp_res.code,
            )
            self._click_button(page, ["Verify"], timeout=4000)

            verified = False
            rejected = False
            for _ in range(12):
                page.wait_for_timeout(500)
                cont = page.get_by_role("button", name="Continue").first
                try:
                    if cont.is_visible(timeout=200) and cont.is_enabled(timeout=200):
                        verified = True
                        break
                except Exception:
                    pass
                if "/your-details" not in str(page.url or ""):
                    verified = True
                    break
                try:
                    txt = (page.evaluate("() => document.body ? document.body.innerText : ''") or "").lower()
                    if "incorrect or expired otp" in txt or "invalid otp" in txt:
                        rejected = True
                        break
                except Exception:
                    pass

            if verified:
                self._log("success", "[UI-Booker] OTP verified by VFS — clicking Continue to Book Appointment...")
                self._click_button(page, ["Continue"], timeout=5000)
                page.wait_for_timeout(1500)
                return True

            if rejected or attempt < max_attempts:
                self._log(
                    "warning",
                    f"[UI-Booker] VFS rejected OTP (incorrect or expired). Re-prompting operator (attempt {attempt + 1}/{max_attempts})...",
                )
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

    def _fill_applicant_form(self, page: Any, client: dict[str, Any]) -> None:
        first_name_loc = page.locator(
            'input[placeholder*="first name" i], input[formcontrolname="firstName"], input[name="firstname"]'
        ).first
        first_name_loc.wait_for(state="visible", timeout=15000)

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

    def _fail(self, error_code: str, message: str, page: Any, *, status: str = "FAILED") -> dict[str, Any]:
        return {
            "status": status,
            "provider_code": self.context.provider_code,
            "route_code": self.context.route_code,
            "operation": "execute",
            "error_code": error_code,
            "message": message,
            "data": {"current_url": str(getattr(page, "url", "") or "")},
        }

    # --- Playbook Step Handlers ---

    def _step_return_to_dashboard(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        from urllib.parse import urlparse

        cur_url = str(getattr(page, "url", "") or "")
        self._log("info", f"[UI-Booker] On non-booking page ({cur_url}) — returning cleanly to VFS Dashboard...")
        if self._click_button(page, ["Go to Dashboard", "Back to Dashboard", "Dashboard"], timeout=2000):
            page.wait_for_timeout(1500)
            return None

        parsed_cur = urlparse(cur_url)
        parsed_ctx = urlparse(self.context.base_url.rstrip("/"))
        if parsed_cur.netloc and parsed_ctx.netloc and parsed_cur.netloc != parsed_ctx.netloc:
            dash_url = f"{parsed_cur.scheme}://{parsed_cur.netloc}/dashboard"
        else:
            dash_url = f"{self.context.base_url.rstrip('/')}/dashboard"
        page.goto(dash_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1500)
        return None

    def _step_start_new_booking(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        if self._click_button(page, ["Start New Booking"], timeout=6000):
            self._log("info", "[UI-Booker] Clicked 'Start New Booking'.")
            page.wait_for_timeout(1200)
        return None

    def _step_select_appointment_details(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        client = clients[0]
        center_hint, cat_hint, subcat_hint = self._resolve_catalog_labels(client)

        if not str(client.get("location_code") or "").strip():
            return self._fail(
                "CLIENT_CONFIG_INCOMPLETE",
                "Client record is missing location_code (Visa Center); refusing to guess a default.",
                page,
            )
        if not str(client.get("category_code") or "").strip():
            return self._fail(
                "CLIENT_CONFIG_INCOMPLETE",
                "Client record is missing category_code (Appointment Category); refusing to guess a default.",
                page,
            )

        if not self._select_dropdown(page, 0, center_hint, strict=True):
            return self._fail(
                "CATALOG_OPTION_NOT_FOUND",
                f"Visa Center '{center_hint}' not found in VFS dropdown.",
                page,
            )
        if not self._select_dropdown(page, 1, cat_hint, strict=True):
            return self._fail(
                "CATALOG_OPTION_NOT_FOUND",
                f"Appointment Category '{cat_hint}' not found in VFS dropdown.",
                page,
            )

        # If VFS displays a 3rd dropdown (Sub-Category) and policy is not 'none', client MUST specify it explicitly!
        sub_policy = resolve_sub_type_policy(
            self.context.route_config,
            str(client.get("location_code") or ""),
            str(client.get("category_code") or ""),
        )
        has_third_dropdown = (page.locator("mat-select:visible").count() > 2) or (page.locator("select:visible").count() > 2)
        if has_third_dropdown and sub_policy != "none":
            if not str(client.get("sub_category_code") or "").strip():
                return self._fail(
                    "CLIENT_SUBCATEGORY_REQUIRED",
                    "VFS requires a Sub-Category for this Appointment Category, but client record has empty sub_category_code; refusing to guess.",
                    page,
                )
            if not self._select_dropdown(page, 2, subcat_hint, strict=True):
                return self._fail(
                    "CATALOG_OPTION_NOT_FOUND",
                    f"Sub-Category '{subcat_hint}' not found in VFS dropdown.",
                    page,
                )

        self._log(
            "info",
            f"[UI-Booker] Selected Appointment Details (center='{center_hint}', category='{cat_hint}', sub='{subcat_hint or 'none'}'). Waiting for VFS slot check...",
        )

        # Dynamically poll up to 12s for CheckIsSlotAvailable to enable Continue, report no slots, or show a Step-1 wait timer
        cont_enabled = False
        for _ in range(24):  # 24 * 500ms = 12s
            page.wait_for_timeout(500)
            cont_btn = page.get_by_role("button", name="Continue").first
            try:
                if cont_btn.is_visible(timeout=200) and cont_btn.is_enabled(timeout=200):
                    cont_enabled = True
                    break
            except Exception:
                pass
            try:
                txt = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
                if "no appointment slots are currently available" in txt.lower():
                    break
                timer_match = re.search(r"wait\s+(\d+)\s+second", txt, re.IGNORECASE)
                if timer_match:
                    wait_s = min(max(int(timer_match.group(1)) + 2, 3), 90)
                    self._log("info", f"[UI-Booker] Step-1 VFS timer requested {timer_match.group(1)}s — waiting {wait_s}s...")
                    page.wait_for_timeout(wait_s * 1000)
            except Exception:
                pass

        if not cont_enabled:
            self._log("warning", "[UI-Booker] VFS UI reports no appointment slots available (Continue button disabled).")
            return self._fail(
                "NO_SLOTS_AVAILABLE",
                "VFS UI reports no appointment slots currently available on Step 1.",
                page,
            )

        page.get_by_role("button", name="Continue").first.click()
        self._log("info", "[UI-Booker] Slots available on UI — advancing to Your Details form...")
        for _ in range(24):  # up to 12s for VFS Angular transition to /your-details
            page.wait_for_timeout(500)
            cur_u = str(getattr(page, "url", "") or "").lower()
            if "/application-detail" not in cur_u or self._any_visible(
                page,
                [
                    'input[placeholder*="first name" i]:visible',
                    'input[formcontrolname="firstName"]:visible',
                    'input[name="firstname"]:visible',
                ],
            ):
                state["appointment_details_submitted"] = True
                break
        state["appointment_details_submitted"] = True
        return None

    def _fill_extra_fields(self, page: Any, client: dict[str, Any]) -> dict[str, Any] | None:
        """Fill declarative `route_config.extra_fields` without country-specific branches."""
        extra_specs = self.context.route_config.get("extra_fields") or []
        for spec in extra_specs:
            if not isinstance(spec, dict):
                continue
            name = str(spec.get("name") or "")
            value_source = str(spec.get("value_source") or "")
            client_key = value_source.split(".", 1)[1] if value_source.startswith("client.") else name
            raw_val = str(client.get(client_key) or "").strip()
            if not raw_val:
                if spec.get("required"):
                    return self._fail(
                        "CLIENT_CONFIG_INCOMPLETE",
                        f"Required extra field '{name}' ({value_source}) is missing from client record.",
                        page,
                    )
                continue

            if spec.get("input_type") == "date":
                raw_val = _to_vfs_date(raw_val)

            loc_spec = spec.get("locator") or {}
            loc_type = str(loc_spec.get("type") or "css").lower()
            loc_val = str(loc_spec.get("value") or "")
            if loc_type == "id":
                css = f"#{loc_val}"
            elif loc_type == "name":
                css = f'[name="{loc_val}"]'
            elif loc_type == "placeholder":
                css = f'[placeholder*="{loc_val}" i]'
            else:
                css = loc_val

            if spec.get("input_type") == "select":
                el = page.locator(css).first
                if el.is_visible(timeout=2000):
                    el.select_option(label=raw_val)
            else:
                filled = self._fill_first_visible(page, [css], raw_val)
                if not filled and spec.get("required"):
                    return self._fail("UI_ELEMENT_MISSING", f"Required extra field '{name}' ({css}) not visible.", page)
        return None

    def _step_human_verification(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        """Generic human verification checkpoint (CAPTCHA / Turnstile / liveness — never bypasses)."""
        checkpoints = self.context.route_config.get("human_verification_checkpoints") or []
        cp = checkpoints[0] if checkpoints else {}
        vtype = str(cp.get("verification_type") or "captcha")
        timeout_sec = int(cp.get("timeout_seconds") or 180)
        self._log(
            "warning",
            f"[UI-Booker] Human verification checkpoint ({vtype}) reached. Waiting up to {timeout_sec}s for operator in Chrome...",
        )
        # Wait until resulting portal state confirms verification (target action button enabled or URL advances)
        start_url = str(page.url or "")
        elapsed_ms = 0
        while elapsed_ms <= timeout_sec * 1000:
            if str(page.url or "") != start_url:
                self._log("success", f"[UI-Booker] Human verification ({vtype}) confirmed via portal transition.")
                return None
            for btn_name in ("Generate OTP", "Send OTP", "Continue", "Verify"):
                btn = page.get_by_role("button", name=btn_name).first
                try:
                    if btn.is_visible(timeout=200) and btn.is_enabled(timeout=200):
                        self._log("success", f"[UI-Booker] Human verification ({vtype}) confirmed ('{btn_name}' enabled).")
                        return None
                except Exception:
                    pass
            page.wait_for_timeout(1000)
            elapsed_ms += 1000
        return self._fail(
            "HUMAN_VERIFICATION_TIMEOUT",
            f"Human verification checkpoint ({vtype}) timed out after {timeout_sec}s.",
            page,
            status="ESCALATED_HITL",
        )

    def _step_fill_and_save_applicants(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        for idx, app_client in enumerate(clients, start=1):
            if idx > 1:
                self._log("info", f"[UI-Booker] Clicking 'Add another applicant' for applicant #{idx}...")
                if not self._click_button(page, ["Add another applicant"], timeout=6000):
                    return self._fail(
                        "UI_ELEMENT_MISSING",
                        f"Could not click 'Add another applicant' for applicant #{idx}.",
                        page,
                    )
                page.wait_for_timeout(1000)

            self._fill_applicant_form(page, app_client)
            extra_err = self._fill_extra_fields(page, app_client)
            if extra_err is not None:
                return extra_err

            # Safety guard: fail cleanly if portal added an unmapped required input we didn't fill
            missing_req = self._find_unmapped_required_fields(page)
            if missing_req:
                return self._fail(
                    "UNMAPPED_REQUIRED_FIELD",
                    f"Portal displayed unmapped required applicant field(s): {', '.join(missing_req)}. Map via route_config.extra_fields.",
                    page,
                    status="ESCALATED_HITL",
                )

            self._log(
                "info",
                f"[UI-Booker] Filled applicant #{idx} ({app_client.get('firstname', '')} {app_client.get('surname', '')}). Clicking Save...",
            )
            if not self._save_with_dynamic_vfs_timer(page):
                self._log("error", "[UI-Booker] Save did not advance to Your Details Summary / Continue.")
                return self._fail(
                    "FORM_VALIDATION_FAILED",
                    "Applicant Save did not advance to Your Details Summary; check validation errors in Chrome.",
                    page,
                )
            self._log("success", f"[UI-Booker] Applicant #{idx} saved — Your Details Summary ready.")
        state["applicants_saved"] = True
        return None

    def _step_summary_continue(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        if not self._click_button(page, ["Continue"], timeout=8000):
            self._log("error", "[UI-Booker] Could not click Continue on Your Details Summary screen.")
            return self._fail(
                "UI_ELEMENT_MISSING",
                "Continue button was not clickable on Your Details Summary screen.",
                page,
            )
        state["summary_continued"] = True
        page.wait_for_timeout(1200)
        return None

    def _step_verify_otp(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        clicked_gen = self._click_button(page, ["Generate OTP", "Send OTP"], timeout=2500)
        has_otp_input = self._any_visible(
            page,
            ['input[placeholder*="otp" i]:visible', 'input[formcontrolname="otp"]:visible', 'input[name="otp"]:visible'],
        )
        if clicked_gen or has_otp_input or self._any_button_visible(page, ["Verify"]):
            self._log("info", "[UI-Booker] On OTP Gate — resolving OTP via provider...")
            if not self.otp_resolver:
                return self._fail(
                    "HITL_REQUIRED",
                    "OTP required on VFS UI but no OTP resolver configured.",
                    page,
                    status="ESCALATED_HITL",
                )
            if not self._resolve_and_verify_otp(page, max_attempts=5):
                self._log("error", "[UI-Booker] OTP verification failed after max attempts.")
                return self._fail(
                    "OTP_VERIFICATION_FAILED",
                    "VFS OTP verification did not succeed across retries/regenerations.",
                    page,
                )
        return None

    def _step_select_date_and_slot(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        # 1. Wait up to 12s for calendar & available date cells to load (advance up to 3 months if needed)
        avail_selector = "td.date-availiable, .fc-daygrid-day.date-availiable, button[data-slot-available='true']"
        date_clicked = False
        for month_hop in range(4):
            for _ in range(24):  # up to 12s on first month, quick on next months
                avail = page.locator(avail_selector).first
                try:
                    if avail.is_visible(timeout=250):
                        chosen_date = avail.get_attribute("data-date") or avail.inner_text().strip()
                        avail.click()
                        self._log("info", f"[UI-Booker] Selected earliest available appointment date ({chosen_date}). Waiting for timeslots...")
                        date_clicked = True
                        break
                except Exception:
                    pass
                page.wait_for_timeout(500)
                if month_hop > 0:
                    break
            if date_clicked:
                break
            next_btn = page.locator('button.fc-next-button, button[aria-label="next month"]').first
            try:
                if next_btn.is_visible(timeout=500) and next_btn.is_enabled(timeout=500):
                    next_btn.click()
                    page.wait_for_timeout(1500)
                else:
                    break
            except Exception:
                break

        if not date_clicked:
            return self._fail("NO_AVAILABLE_DATE", "No available date cell found on /book-appointment calendar.", page)

        # 2. Wait up to 10s for Standard timeslot radios (`STRadio*`) to render — avoid Premium Lounge (`PLRadio*`)
        slot_selected = False
        for _ in range(20):  # 20 * 500ms = 10s
            for sel in (
                'input[name="SlotRadio"][id^="STRadio"]',
                'input[name="SlotRadio"]',
                'input[type="radio"][name*="slot" i]',
            ):
                loc = page.locator(sel).first
                try:
                    if loc.is_visible(timeout=250):
                        loc.click(force=True)
                        slot_id = loc.get_attribute("id") or sel
                        self._log("info", f"[UI-Booker] Selected Standard timeslot ({slot_id}).")
                        slot_selected = True
                        break
                except Exception:
                    continue
            if slot_selected:
                break
            page.wait_for_timeout(500)

        if not slot_selected:
            return self._fail("NO_TIMESLOT_AVAILABLE", "Timeslot radio buttons did not render after clicking date.", page)

        # 3. Wait for Continue to enable and click it to advance to Step 4 (Services)
        if not self._wait_and_click_enabled_button(page, ["Continue"], timeout_sec=10):
            return self._fail("UI_ELEMENT_MISSING", "Continue button did not enable after selecting timeslot.", page)
        page.wait_for_timeout(1500)
        return None

    def _step_skip_services(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        # Wait up to 12s for /services page to finish loading and click Continue (skip optional paid VAS)
        if "/services" in str(page.url or ""):
            self._log("info", "[UI-Booker] On Services page — skipping optional add-ons and clicking Continue...")
            self._wait_and_click_enabled_button(page, ["Continue"], timeout_sec=12)
            page.wait_for_timeout(1500)
        else:
            # Handle routes that may or may not display a Services page
            for _ in range(12):
                if "/services" in str(page.url or ""):
                    self._log("info", "[UI-Booker] On Services page — skipping optional add-ons and clicking Continue...")
                    self._wait_and_click_enabled_button(page, ["Continue"], timeout_sec=12)
                    page.wait_for_timeout(1500)
                    break
                if "/review" in str(page.url or ""):
                    break
                page.wait_for_timeout(500)
        return None

    def _accept_review_checkboxes(self, page: Any) -> tuple[int, int]:
        """Check all visible Terms & Conditions checkboxes on /review-pay (Angular mat-checkbox or native input)."""
        try:
            page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
        except Exception:
            pass
        page.wait_for_timeout(400)

        # Prefer Angular Material mat-checkbox:visible on VFS; fall back to native input[type='checkbox']:visible
        mat_cbs = page.locator("mat-checkbox:visible")
        mat_count = mat_cbs.count()
        checked_count = 0
        if mat_count > 0:
            for idx in range(mat_count):
                wrapper = mat_cbs.nth(idx)
                inp = wrapper.locator("input[type='checkbox']").first
                try:
                    wrapper.scroll_into_view_if_needed(timeout=2000)
                except Exception:
                    pass
                try:
                    if not inp.is_checked():
                        wrapper.click(force=True, timeout=3000)
                        page.wait_for_timeout(200)
                    if not inp.is_checked():
                        inp.check(force=True, timeout=3000)
                    if inp.is_checked():
                        checked_count += 1
                except Exception:
                    pass
            return checked_count, mat_count

        native_cbs = page.locator("input[type='checkbox']:visible")
        native_count = native_cbs.count()
        for idx in range(native_count):
            cb = native_cbs.nth(idx)
            try:
                cb.scroll_into_view_if_needed(timeout=2000)
                if not cb.is_checked():
                    cb.check(force=True, timeout=3000)
                if cb.is_checked():
                    checked_count += 1
            except Exception:
                pass
        return checked_count, native_count

    def _find_unmapped_required_fields(self, page: Any) -> list[str]:
        """Inspect visible form inputs/selects marked required that are still empty after standard + extra_fields."""
        try:
            missing = page.evaluate(
                """() => {
                    const out = [];
                    const els = document.querySelectorAll('input[required], select[required], textarea[required], input[aria-required="true"], mat-select[required]');
                    for (const el of els) {
                        const rect = el.getBoundingClientRect();
                        if (!rect || (rect.width === 0 && rect.height === 0)) continue;
                        const tag = el.tagName.toLowerCase();
                        const type = (el.getAttribute('type') || '').toLowerCase();
                        if (type === 'checkbox' || type === 'radio' || type === 'hidden') continue;
                        let empty = false;
                        if (tag === 'mat-select') {
                            const valText = (el.querySelector('.mat-mdc-select-value-text, .mat-select-value-text')?.textContent || '').trim();
                            empty = !valText || /^select$/i.test(valText);
                        } else {
                            empty = !String(el.value || '').trim();
                        }
                        if (empty) {
                            const desc = el.getAttribute('formcontrolname') || el.getAttribute('name') || el.getAttribute('placeholder') || el.id || tag;
                            out.push(desc);
                        }
                    }
                    return out;
                }"""
            )
            return list(missing or [])
        except Exception:
            return []

    def _classify_screen(self, page: Any, state: dict[str, Any]) -> str:
        """Classify the live DOM + URL into a canonical booking screen state."""
        cur_url = str(getattr(page, "url", "") or "").lower()
        if state.get("reference_number") or any(m in cur_url for m in ("/pg-component/", "/icheckout/", "/payment", "ccavenue")):
            return "PAYMENT_GATEWAY"

        # Review & Pay (URL or visible Pay Online button)
        if "/review" in cur_url or self._any_button_visible(page, ["Pay Online", "Continue to Payment"]):
            return "REVIEW_PAY"

        # Optional VAS Services
        if "/services" in cur_url:
            return "VAS_SERVICES"

        # Book Appointment / Calendar & Timeslots
        if "/book-appointment" in cur_url or self._any_visible(
            page,
            [
                "td.date-availiable",
                ".fc-daygrid",
                "button[data-slot-available='true']",
                'input[name="SlotRadio"]:visible',
            ],
        ):
            return "CALENDAR_SLOT"

        # OTP Gate (either Generate/Send OTP or active OTP input/Verify button)
        if (
            self._any_button_visible(page, ["Generate OTP", "Send OTP", "Verify"])
            or self._any_visible(page, ['input[placeholder*="otp" i]:visible', 'input[formcontrolname="otp"]:visible', 'input[name="otp"]:visible'])
        ):
            # If CAPTCHA is visible AND Generate OTP / Verify / Continue are disabled, pause cleanly in HUMAN_VERIFICATION first
            has_captcha = self._any_visible(
                page,
                [
                    'iframe[src*="recaptcha"]:visible',
                    'iframe[src*="turnstile"]:visible',
                    'iframe[src*="hcaptcha"]:visible',
                    ".cf-turnstile:visible",
                    ".g-recaptcha:visible",
                ],
            )
            if has_captcha and not self._any_visible_enabled(page, ["Generate OTP", "Send OTP", "Verify", "Continue"]):
                return "HUMAN_VERIFICATION"
            return "OTP_GATE"

        # Applicant Details Form vs Saved Summary (only enter APPLICANT_FORM before applicants are saved)
        if not state.get("applicants_saved") and self._any_visible(
            page,
            [
                'input[placeholder*="first name" i]:visible',
                'input[formcontrolname="firstName"]:visible',
                'input[name="firstname"]:visible',
            ],
        ):
            return "APPLICANT_FORM"

        if (
            not state.get("summary_continued")
            and (
                "/your-details" in cur_url
                or self._any_button_visible(page, ["Add another applicant"])
                or (state.get("applicants_saved") and self._any_button_visible(page, ["Continue"]))
            )
        ):
            return "APPLICANT_SUMMARY"

        # Post-booking confirmation or Terms/policy pages -> return to Dashboard first
        if "/confirmation" in cur_url or "/termsandconditions" in cur_url:
            return "CONFIRMATION"

        # Appointment Details dropdowns (/application-detail — require >= 2 dropdowns so global header language select never false-matches)
        if (
            not state.get("appointment_details_submitted")
            and not state.get("applicants_saved")
            and "/your-details" not in cur_url
            and (
                "/application-detail" in cur_url
                or (
                    not self._any_button_visible(page, ["Start New Booking"])
                    and (page.locator("mat-select:visible").count() >= 2 or page.locator("select:visible").count() >= 2)
                )
            )
        ):
            return "APPOINTMENT_DETAILS"

        # Dashboard (Start New Booking)
        if "/dashboard" in cur_url or self._any_button_visible(page, ["Start New Booking"]):
            return "DASHBOARD"

        return "UNKNOWN"

    def _step_review_and_pay_online(self, page: Any, clients: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
        # 1. Wait until navigation leaves /services or /book-appointment and reaches /review-pay (prevents touching stale /services checkboxes!)
        for _ in range(30):  # up to 15s
            cur_u = str(page.url or "").lower()
            if "/services" not in cur_u and "/book-appointment" not in cur_u:
                break
            page.wait_for_timeout(500)

        # 2. Wait up to 15s for visible Terms & Conditions checkboxes to mount on /review-pay
        for _ in range(30):
            try:
                if page.locator("mat-checkbox:visible").count() > 0 or page.locator("input[type='checkbox']:visible").count() > 0:
                    break
            except Exception:
                pass
            page.wait_for_timeout(500)
        page.wait_for_timeout(600)  # allow all Angular Material checkboxes to finish mounting

        checked, total = self._accept_review_checkboxes(page)
        if total > 0:
            self._log("info", f"[UI-Booker] Accepted {checked}/{total} Terms & Conditions checkbox(es) on Review page.")
        else:
            self._log("warning", "[UI-Booker] No visible Terms checkboxes found on Review page; checking Pay Online button...")

        page.wait_for_timeout(500)

        # 3. Click 'Pay Online' once enabled (with one quick checkbox re-check if still disabled)
        self._log("info", "[UI-Booker] Clicking 'Pay Online'...")
        if not self._wait_and_click_enabled_button(page, ["Pay Online", "Continue to Payment"], timeout_sec=5):
            checked2, total2 = self._accept_review_checkboxes(page)
            if total2 > 0:
                self._log("info", f"[UI-Booker] Re-verified {checked2}/{total2} Terms checkbox(es) on Review page.")
            if not self._wait_and_click_enabled_button(page, ["Pay Online", "Continue to Payment"], timeout_sec=8):
                return self._fail("UI_ELEMENT_MISSING", "Pay Online button did not become enabled on Review page.", page)

        # 3. VFS opens a confirmation modal with a 'Continue' button that fires POST /appointment/schedule
        page.wait_for_timeout(1500)
        if self._wait_and_click_enabled_button(page, ["Continue"], timeout_sec=6):
            self._log("info", "[UI-Booker] Clicked 'Continue' on Payment confirmation modal — waiting for Payment Gateway...")

        # 4. Wait for POST /appointment/schedule Ref# or Payment Gateway redirect (handles dynamic ~31s Review cooldown timer)
        waited_review_timer = False
        for _ in range(30):
            cur = str(page.url or "").lower()
            if state.get("reference_number") or any(m in cur for m in ("/pg-component/", "/icheckout/", "/payment", "ccavenue")):
                break
            try:
                body_txt = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
                timer_match = re.search(r"wait\s+(\d+)\s+second", body_txt, re.IGNORECASE)
                if timer_match and not waited_review_timer:
                    waited_review_timer = True
                    wait_s = min(max(int(timer_match.group(1)) + 2, 3), 60)
                    self._log("info", f"[UI-Booker] Review-Pay VFS timer requested {timer_match.group(1)}s — waiting {wait_s}s before retrying Continue...")
                    page.wait_for_timeout(wait_s * 1000)
                    self._wait_and_click_enabled_button(page, ["Continue"], timeout_sec=6)
                    continue
            except Exception:
                pass
            page.wait_for_timeout(500)
        return None

    def execute_booking(
        self,
        page: Any,
        client_or_clients: dict[str, Any] | list[dict[str, Any]],
        *,
        enforce_verified_path: bool = False,
    ) -> dict[str, Any]:
        """Execute the ordered playbook steps from `route_config.workflow_steps` and stop at Payment Gateway."""
        clients = client_or_clients if isinstance(client_or_clients, list) else [client_or_clients]
        captured_ref: dict[str, Any] = {"reference_number": "", "payment_url": ""}

        # Layer-2 Appointment Path Guard (blocks UNAVAILABLE always; blocks unverified paths when enforce_verified_path=True)
        primary_client = clients[0] if clients else {}
        path_entry = resolve_appointment_path(
            self.context.route_config,
            str(primary_client.get("location_code") or ""),
            str(primary_client.get("category_code") or ""),
            str(primary_client.get("sub_category_code") or ""),
        )
        if path_entry and str(path_entry.get("status") or "").upper() == "UNAVAILABLE":
            return self._fail(
                "PATH_UNAVAILABLE",
                f"Appointment path '{path_entry.get('path_id')}' is marked UNAVAILABLE on portal.",
                page,
            )
        if enforce_verified_path and (self.context.route_config.get("appointment_paths") or []):
            if not path_entry or not path_entry.get("bookable"):
                p_status = str((path_entry or {}).get("status") or "UNTRACKED")
                return self._fail(
                    "PATH_NOT_VERIFIED",
                    f"Appointment path is not yet bookable for auto-execution (status={p_status}). Run manually to verify and promote.",
                    page,
                )

        state_handlers: dict[str, Callable[[Any, list[dict[str, Any]], dict[str, Any]], dict[str, Any] | None]] = {
            "CONFIRMATION": self._step_return_to_dashboard,
            "DASHBOARD": self._step_start_new_booking,
            "APPOINTMENT_DETAILS": self._step_select_appointment_details,
            "APPLICANT_FORM": self._step_fill_and_save_applicants,
            "APPLICANT_SUMMARY": self._step_summary_continue,
            "HUMAN_VERIFICATION": self._step_human_verification,
            "OTP_GATE": self._step_verify_otp,
            "CALENDAR_SLOT": self._step_select_date_and_slot,
            "VAS_SERVICES": self._step_skip_services,
            "REVIEW_PAY": self._step_review_and_pay_online,
        }

        variants = self.context.route_config.get("workflow_variants") or {}
        wf_ref = str((path_entry or {}).get("workflow_ref") or "default")
        if wf_ref != "default" and wf_ref in variants:
            expected_steps = list(variants[wf_ref])
        else:
            expected_steps = list(self.context.route_config.get("workflow_steps") or DEFAULT_VFS_WORKFLOW_STEPS)

        screens_visited: list[str] = []
        drift_events: list[dict[str, str]] = []
        visit_counts: dict[str, int] = {}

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
            self._log(
                "info",
                f"[UI-Booker] Starting Policy-Bounded Screen State Machine for {self.context.route_code} ({clients[0].get('firstname', '')} {clients[0].get('surname', '')})...",
            )

            max_transitions = 18
            for _ in range(max_transitions):
                # Allow short Angular SPA settle or dynamic VFS countdown timers on UNKNOWN/transitioning screens
                screen = self._classify_screen(page, captured_ref)
                if screen == "UNKNOWN":
                    self._wait_if_vfs_countdown_present(page, "Transition")
                    for _w in range(10):
                        page.wait_for_timeout(400)
                        screen = self._classify_screen(page, captured_ref)
                        if screen != "UNKNOWN":
                            break

                if not screens_visited or screens_visited[-1] != screen:
                    screens_visited.append(screen)

                if screen == "PAYMENT_GATEWAY":
                    break

                if screen == "UNKNOWN":
                    return self._fail(
                        "UNKNOWN_PORTAL_SCREEN",
                        f"Stopped safely on unrecognized portal screen ({page.url}).",
                        page,
                        status="ESCALATED_HITL",
                    )

                # Policy drift detection (informational telemetry when actual screens differ from declared playbook)
                if screen == "OTP_GATE" and not self.context.otp_policy.enabled:
                    msg = f"WORKFLOW_DRIFT_DETECTED: OTP_GATE appeared on route {self.context.route_code} where otp_policy.enabled=false; handling safely via otp_resolver."
                    self._log("warning", f"[UI-Booker] {msg}")
                    drift_events.append({"expected": "no_otp", "observed": "OTP_GATE", "message": msg})
                if screen == "VAS_SERVICES" and "skip_services" not in expected_steps:
                    msg = f"WORKFLOW_DRIFT_DETECTED: VAS_SERVICES (/services) appeared on {self.context.route_code} despite omission in workflow_steps."
                    self._log("warning", f"[UI-Booker] {msg}")
                    drift_events.append({"expected": "skip_services_omitted", "observed": "VAS_SERVICES", "message": msg})

                visit_counts[screen] = visit_counts.get(screen, 0) + 1
                if visit_counts[screen] > 3:
                    return self._fail(
                        "STATE_MACHINE_STALL",
                        f"Screen state '{screen}' repeated >3 times without advancing ({page.url}).",
                        page,
                    )

                handler = state_handlers.get(screen)
                if not handler:
                    return self._fail("UNHANDLED_SCREEN_STATE", f"No handler registered for '{screen}'.", page)

                step_err = handler(page, clients, captured_ref)
                if step_err is not None:
                    step_err.setdefault("data", {})
                    step_err["data"]["screens_visited"] = screens_visited
                    step_err["data"]["drift_events"] = drift_events
                    step_err["data"]["state_machine_mode"] = "policy_bounded_adaptive"
                    return step_err

                page.wait_for_timeout(350)

            current_url = str(page.url or "")
            ref_no = captured_ref["reference_number"]
            pay_url = captured_ref["payment_url"] or current_url
            is_payment_page = bool(ref_no) or any(
                marker in current_url.lower() for marker in ("/pg-component/", "/icheckout/", "/payment", "ccavenue")
            )
            if not is_payment_page:
                self._log("error", f"[UI-Booker] Booking did not reach Payment Gateway (stopped at {current_url}).")
                err = self._fail(
                    "PAYMENT_PAGE_NOT_REACHED",
                    f"Booking did not reach Payment Gateway (current page: {current_url}).",
                    page,
                )
                err["data"]["screens_visited"] = screens_visited
                err["data"]["drift_events"] = drift_events
                return err

            if self.payment_card_provider is not None:
                try:
                    authorized_card = self.payment_card_provider()
                except Exception as exc:
                    self._log("warning", f"[UI-Booker] Authorized card lookup failed: {exc}")
                    authorized_card = None

                if isinstance(authorized_card, dict) and authorized_card.get("card_number"):
                    auto_pay_res = self._execute_automated_payment(
                        page,
                        authorized_card,
                        ref_no=ref_no,
                        pay_url=pay_url,
                        screens_visited=screens_visited,
                        drift_events=drift_events,
                    )
                    if auto_pay_res is not None:
                        return auto_pay_res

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
                    "state_machine_mode": "policy_bounded_adaptive",
                    "screens_visited": screens_visited,
                    "drift_events": drift_events,
                },
            }
        finally:
            try:
                page.remove_listener("response", _on_response)
            except Exception:
                pass

    @staticmethod
    def _fill_in_contexts(contexts: list[Any], selectors: list[str], value: str) -> bool:
        if not value:
            return False
        for ctx in contexts:
            for sel in selectors:
                try:
                    loc = ctx.locator(sel).first
                    if loc.count() > 0 and loc.is_visible():
                        loc.fill(value)
                        return True
                except Exception:
                    continue
        return False

    @staticmethod
    def _click_in_contexts(contexts: list[Any], labels: list[str]) -> bool:
        for ctx in contexts:
            for label in labels:
                for sel in (
                    f'button:has-text("{label}")',
                    f'input[type="submit"][value*="{label}" i]',
                    f'a:has-text("{label}")',
                ):
                    try:
                        loc = ctx.locator(sel).first
                        if loc.count() > 0 and loc.is_visible() and loc.is_enabled():
                            loc.click()
                            return True
                    except Exception:
                        continue
        return False

    def _execute_automated_payment(
        self,
        page: Any,
        card: dict[str, Any],
        *,
        ref_no: str,
        pay_url: str,
        screens_visited: list[str],
        drift_events: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Attempt automated card checkout + 3DS SMS OTP completion; returns None to fall back to manual."""
        last4 = str(card.get("card_last4") or str(card.get("card_number") or "")[-4:])
        self._log("info", f"[UI-Pay] Attempting automated checkout with authorized card ••••{last4}...")

        contexts: list[Any] = [page]
        try:
            contexts.extend([f for f in page.frames if f != page.main_frame])
        except Exception:
            pass

        pan_filled = self._fill_in_contexts(
            contexts,
            [
                'input[name*="cardNumber" i]',
                'input[name*="card_number" i]',
                'input[id*="cardNumber" i]',
                'input[autocomplete="cc-number"]',
                'input[placeholder*="card number" i]',
            ],
            str(card.get("card_number") or ""),
        )
        if not pan_filled:
            self._log("warning", "[UI-Pay] Card number input not detected on gateway; falling back to manual checkout.")
            return None

        exp_mm = str(card.get("expiry_month") or "").zfill(2)
        exp_yyyy = str(card.get("expiry_year") or "")
        exp_yy = exp_yyyy[-2:] if len(exp_yyyy) >= 2 else exp_yyyy

        mm_yy_filled = self._fill_in_contexts(
            contexts,
            [
                'input[autocomplete="cc-exp"]',
                'input[name*="expiry" i]',
                'input[placeholder*="MM/YY" i]',
                'input[placeholder*="MM / YY" i]',
            ],
            f"{exp_mm}/{exp_yy}",
        )
        if not mm_yy_filled:
            self._fill_in_contexts(
                contexts,
                ['input[autocomplete="cc-exp-month"]', 'input[name*="expMonth" i]', 'input[name*="month" i]'],
                exp_mm,
            )
            self._fill_in_contexts(
                contexts,
                ['input[autocomplete="cc-exp-year"]', 'input[name*="expYear" i]', 'input[name*="year" i]'],
                exp_yyyy,
            )

        self._fill_in_contexts(
            contexts,
            [
                'input[autocomplete="cc-csc"]',
                'input[name*="cvv" i]',
                'input[name*="cvc" i]',
                'input[id*="cvv" i]',
                'input[placeholder*="cvv" i]',
            ],
            str(card.get("cvv") or ""),
        )
        self._fill_in_contexts(
            contexts,
            [
                'input[autocomplete="cc-name"]',
                'input[name*="cardHolder" i]',
                'input[name*="holder" i]',
                'input[placeholder*="name on card" i]',
            ],
            str(card.get("cardholder_name") or "Cardholder"),
        )

        self._click_in_contexts(contexts, ["Pay Now", "Make Payment", "Pay", "Submit", "Proceed"])

        # Poll for payment confirmation OR 3DS OTP challenge
        otp_submitted = False
        for _ in range(30):
            page.wait_for_timeout(1000)
            cur_url = str(page.url or "").lower()
            try:
                body_txt = (page.evaluate("() => document.body ? document.body.innerText : ''") or "").lower()
            except Exception:
                body_txt = ""

            if any(k in cur_url for k in ("/confirmation", "/receipt", "payment-success")) or any(
                k in body_txt for k in ("payment successful", "appointment confirmed", "booking confirmed", "payment has been received")
            ):
                self._log("success", f"[UI-Pay] Payment confirmed automatically using card ••••{last4} (ref={ref_no or 'see portal'}).")
                return {
                    "status": "BOOKED",
                    "provider_code": self.context.provider_code,
                    "route_code": self.context.route_code,
                    "operation": "execute",
                    "message": f"Appointment booked & paid automatically (card ••••{last4}).",
                    "data": {
                        "reference_number": ref_no,
                        "payment_url": pay_url,
                        "card_last4": last4,
                        "auto_paid": True,
                        "screens_visited": screens_visited,
                        "drift_events": drift_events,
                    },
                }

            if not otp_submitted and self.payment_otp_fetcher is not None:
                live_contexts: list[Any] = [page]
                try:
                    live_contexts.extend([f for f in page.frames if f != page.main_frame])
                except Exception:
                    pass

                otp_selectors = [
                    'input[name*="otp" i]',
                    'input[id*="otp" i]',
                    'input[placeholder*="otp" i]',
                    'input[autocomplete="one-time-code"]',
                    'input[name*="passcode" i]',
                    'input[name*="challenge" i]',
                ]
                has_3ds_input = False
                for ctx in live_contexts:
                    for sel in otp_selectors:
                        try:
                            loc = ctx.locator(sel).first
                            if loc.count() > 0 and loc.is_visible():
                                has_3ds_input = True
                                break
                        except Exception:
                            continue
                    if has_3ds_input:
                        break

                if has_3ds_input:
                    self._log("info", f"[UI-Pay] 3DS OTP challenge detected for card ••••{last4}; polling Control Plane...")
                    otp_code = self.payment_otp_fetcher(card)
                    if not otp_code:
                        self._log("warning", f"[UI-Pay] Timed out waiting for 3DS OTP for card ••••{last4}; handing off to manual.")
                        return None
                    self._fill_in_contexts(live_contexts, otp_selectors, otp_code)
                    self._click_in_contexts(live_contexts, ["Submit", "Confirm", "Verify", "Continue", "Pay"])
                    otp_submitted = True

        self._log("warning", "[UI-Pay] Automated payment confirmation not reached within timeout; parking for manual review.")
        return None
