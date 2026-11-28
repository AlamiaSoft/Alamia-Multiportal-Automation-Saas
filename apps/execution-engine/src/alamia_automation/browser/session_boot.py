"""Browser-assisted Playwright session boot & in-browser Fetch HTTP client.

Keeps the authenticated Chrome tab open so VFSAdapter executes Lift API calls
directly inside the real browser context (exact TLS, cf_clearance, Origin,
clientsource, and route headers) with zero Cloudflare 403 mismatch.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from alamia_automation.capabilities.models import AdapterError
from alamia_automation.context.portal_context import AccountMaterial, PortalContext


@dataclass
class BrowserFetchResponse:
    status_code: int
    _body: Any

    def json(self) -> Any:
        return self._body


class PlaywrightFetchHttpClient:
    """Executes HTTP POST/PUT calls inside a live authenticated Playwright Page via fetch()."""

    def __init__(self, page: Any, default_headers: dict[str, str] | None = None) -> None:
        self._page = page
        self._default_headers = dict(default_headers or {})

    def _call(
        self,
        method: str,
        url: str,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> BrowserFetchResponse:
        merged_headers: dict[str, str] = {}
        if headers:
            for k, v in headers.items():
                # Browser automatically sets Origin/Referer/User-Agent; skip restricted header 'referer'
                if k.lower() == "referer":
                    continue
                merged_headers[k] = v
        # Observed live browser headers (e.g. VFS encrypted `clientsource`, `route`) take precedence over static defaults
        merged_headers.update(self._default_headers)

        res = self._page.evaluate(
            """async ({ method, url, body, headers }) => {
                const resp = await fetch(url, {
                    method,
                    headers,
                    credentials: "include",
                    body: body !== null ? JSON.stringify(body) : undefined
                });
                const text = await resp.text();
                let parsed = {};
                try { parsed = JSON.parse(text); } catch { parsed = { _raw: text.slice(0, 300) }; }
                return { status: resp.status, body: parsed };
            }""",
            {"method": method, "url": url, "body": json_body, "headers": merged_headers},
        )
        return BrowserFetchResponse(status_code=int(res["status"]), _body=res["body"])

    def post(
        self,
        url: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ) -> BrowserFetchResponse:
        return self._call("POST", url, json, headers)

    def put(
        self,
        url: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 15,
    ) -> BrowserFetchResponse:
        return self._call("PUT", url, json, headers)


class LiveBrowserSession:
    """Context manager keeping an authenticated Playwright page open for adapter execution.

    Supports reusing an already-authenticated CDP tab + cached auth_token/headers for a route
    so repeated polls and bookings never re-open /login or trigger VFS login rate limits.
    """

    def __init__(
        self,
        context: PortalContext,
        account: AccountMaterial,
        *,
        headless: bool = False,
        login_timeout_seconds: int = 180,
        cdp_url: str | None = None,
        keep_tab_open: bool = True,
        cached_auth_token: str | None = None,
        cached_headers: dict[str, str] | None = None,
    ) -> None:
        self.context = context
        self.account = account
        self.headless = headless
        self.login_timeout_seconds = login_timeout_seconds
        self.cdp_url = cdp_url
        self.keep_tab_open = keep_tab_open
        self._cached_auth_token = cached_auth_token
        self._cached_headers = dict(cached_headers or {})

        self._pw_cm: Any = None
        self._browser: Any = None
        self._close_browser = False
        self.page: Any = None
        self.auth_token: str | None = None
        self.observed_headers: dict[str, str] = {}
        self.cookies: list[dict[str, Any]] = []
        self.http_client: PlaywrightFetchHttpClient | None = None
        self.reused_session: bool = False

    def __enter__(self) -> "LiveBrowserSession":
        from playwright.sync_api import sync_playwright

        base_prefix = self.context.base_url.rstrip("/")
        login_url = f"{base_prefix}/login"
        self._pw_cm = sync_playwright()
        p = self._pw_cm.__enter__()

        if self.cdp_url:
            print(f"[browser-boot] Connecting to existing Chrome via CDP: {self.cdp_url}", flush=True)
            self._browser = p.chromium.connect_over_cdp(self.cdp_url)
            browser_ctx = self._browser.contexts[0] if self._browser.contexts else self._browser.new_context()
            self._close_browser = False

            # Fast path: reuse an already-authenticated tab for this exact route (even across restarts via sessionStorage JWT!)
            for existing_page in browser_ctx.pages:
                try:
                    p_url = str(existing_page.url or "")
                except Exception:
                    continue
                if p_url.startswith("view-source:"):
                    continue
                if p_url.startswith(base_prefix) and "/login" not in p_url:
                    tok = self._cached_auth_token
                    if not tok:
                        try:
                            tok = existing_page.evaluate(
                                """() => {
                                    for (let i = 0; i < sessionStorage.length; i++) {
                                        const k = sessionStorage.key(i);
                                        if (k && (k.toLowerCase().includes("jwt") || k.toLowerCase().includes("token"))) {
                                            const v = (sessionStorage.getItem(k) || "").replace(/^"|"$/g, "");
                                            if (v.length > 20) return v;
                                        }
                                    }
                                    return "";
                                }"""
                            ) or None
                        except Exception:
                            tok = None
                    if tok:
                        print(f"[browser-boot] Reusing live authenticated tab (zero-login recovery): {p_url}", flush=True)
                        self.page = existing_page
                        self.auth_token = str(tok)
                        self.observed_headers = dict(self._cached_headers)
                        self.cookies = browser_ctx.cookies()
                        self.http_client = PlaywrightFetchHttpClient(self.page, default_headers=self.observed_headers)
                        self.reused_session = True
                        return self

            self.page = browser_ctx.new_page()
        else:
            print(f"[browser-boot] Launching Chromium (headless={self.headless}) for {login_url}...", flush=True)
            self._browser = p.chromium.launch(headless=self.headless, args=["--disable-blink-features=AutomationControlled"])
            ctx_kwargs: dict[str, Any] = {}
            if self.account.proxy_string:
                ctx_kwargs["proxy"] = {"server": self.account.proxy_string}
            browser_ctx = self._browser.new_context(**ctx_kwargs)
            self.page = browser_ctx.new_page()
            self._close_browser = True

        def _on_response(response: Any) -> None:
            url = str(getattr(response, "url", ""))
            if any(path in url for path in ("/user/login", "/api/v1/auth/login")):
                status = getattr(response, "status", 0)
                print(f"[browser-boot] Observed login response: {status} {url}", flush=True)
                try:
                    req_hdrs = response.request.headers or {}
                    for hk in ("clientsource", "route"):
                        if hk in req_hdrs:
                            self.observed_headers[hk] = str(req_hdrs[hk])
                except Exception:
                    pass
                if status == 200:
                    try:
                        body = response.json()
                        if isinstance(body, dict):
                            tok = body.get("accessToken") or body.get("token")
                            if tok:
                                self.auth_token = str(tok)
                    except Exception:
                        pass

        self.page.on("response", _on_response)
        print(f"[browser-boot] Navigating to {login_url}...", flush=True)
        self.page.goto(login_url, wait_until="domcontentloaded", timeout=60000)

        # Wait for Angular login form to render after initial splash/loader
        try:
            pwd_loc = self.page.locator('input[type="password"]').first
            pwd_loc.wait_for(state="visible", timeout=25000)

            try:
                reject_btn = self.page.get_by_role("button", name="Reject All")
                if reject_btn.is_visible(timeout=1500):
                    reject_btn.click()
            except Exception:
                pass

            email_loc = self.page.locator(
                'input[id="email"], input[placeholder*="jane.doe" i], input[formcontrolname="username"], input[type="email"]'
            ).first
            if email_loc.is_visible(timeout=3000):
                email_loc.fill(self.account.username)
            pwd_loc.fill(self.account.password)
            print("[browser-boot] Credentials pre-filled. Watching Sign In button to auto-submit once Turnstile passes...", flush=True)
        except Exception:
            print("[browser-boot] Login form took longer than expected; waiting for manual Sign In...", flush=True)

        deadline_ms = self.login_timeout_seconds * 1000
        elapsed = 0
        auto_clicked_at: int | None = None
        while self.auth_token is None and elapsed < deadline_ms:
            # Immediately abort & quarantine if VFS displays 429001 Access Restricted for User ID
            try:
                page_txt = (self.page.evaluate("() => document.body ? document.body.innerText : ''") or "").lower()
                if "429001" in page_txt or "access restricted for user id" in page_txt:
                    raise AdapterError(
                        "ACCOUNT_RESTRICTED_429001",
                        "VFS restricted this User ID (429001). Quarantining account for 24h.",
                        retryable=False,
                    )
            except AdapterError:
                raise
            except Exception:
                pass

            # Automatically click Sign In as soon as Cloudflare Turnstile enables the button
            if auto_clicked_at is None or (elapsed - auto_clicked_at) >= 12000:
                try:
                    sign_in_btn = self.page.locator(
                        'button:has-text("Sign In"), button[type="submit"]'
                    ).first
                    if sign_in_btn.is_visible(timeout=200) and sign_in_btn.is_enabled(timeout=200):
                        sign_in_btn.click()
                        auto_clicked_at = elapsed
                        print("[browser-boot] Sign In button enabled — auto-clicked Sign In.", flush=True)
                except Exception:
                    pass
            self.page.wait_for_timeout(500)
            elapsed += 500

        # Brief settle so Angular finishes dashboard transition
        if self.auth_token:
            self.page.wait_for_timeout(1500)

        self.cookies = browser_ctx.cookies()
        self.http_client = PlaywrightFetchHttpClient(self.page, default_headers=self.observed_headers)
        return self

    def open_payment_handoff(self, payment_url: str | None = None) -> None:
        """Bring the live Chrome tab to front and navigate to the payment gateway URL if provided."""
        if not self.page:
            return
        try:
            self.page.bring_to_front()
            if payment_url:
                self.page.goto(payment_url, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            pass

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        try:
            if self._close_browser and self._browser:
                self._browser.close()
            elif not self.keep_tab_open and self.page:
                self.page.close()
        finally:
            if self._pw_cm:
                self._pw_cm.__exit__(exc_type, exc, tb)
