"""Browser-assisted Playwright session boot for portals with WAF/Turnstile login.

Opens any route's `base_url` login page, optionally dismisses OneTrust cookie banners,
fills portal credentials, and intercepts the live auth token from the login response
so fast API monitoring/execution can proceed without brittle DOM clicking.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from alamia_automation.context.portal_context import AccountMaterial, PortalContext


@dataclass
class BootedSession:
    auth_token: str | None
    cookies: list[dict[str, Any]]
    page_url: str


def boot_browser_session(
    context: PortalContext,
    account: AccountMaterial,
    *,
    headless: bool = False,
    login_timeout_seconds: int = 180,
) -> BootedSession:
    """Launch Playwright on the route's login page and wait for authenticated session token."""
    from playwright.sync_api import sync_playwright

    login_url = f"{context.base_url.rstrip('/')}/login"
    captured_token: dict[str, str | None] = {"token": None}

    with sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {"headless": headless}
        browser = p.chromium.launch(**launch_kwargs)
        ctx_kwargs: dict[str, Any] = {}
        if account.proxy_string:
            ctx_kwargs["proxy"] = {"server": account.proxy_string}
        browser_ctx = browser.new_context(**ctx_kwargs)
        page = browser_ctx.new_page()

        def _on_response(response: Any) -> None:
            url = str(getattr(response, "url", ""))
            if any(path in url for path in ("/user/login", "/api/v1/auth/login")):
                if getattr(response, "status", 0) == 200:
                    try:
                        body = response.json()
                        if isinstance(body, dict):
                            tok = body.get("accessToken") or body.get("token")
                            if tok:
                                captured_token["token"] = str(tok)
                    except Exception:
                        pass

        page.on("response", _on_response)
        page.goto(login_url, wait_until="domcontentloaded", timeout=60000)

        # Best-effort OneTrust cookie banner dismissal (noted from reference research)
        try:
            reject_btn = page.get_by_role("button", name="Reject All")
            if reject_btn.is_visible(timeout=2500):
                reject_btn.click()
        except Exception:
            pass

        # Best-effort credential pre-fill (operator completes Turnstile/CAPTCHA if prompted)
        try:
            email_loc = page.locator('input[type="email"], input[formcontrolname="username"], input[name="username"]').first
            pwd_loc = page.locator('input[type="password"]').first
            if email_loc.is_visible(timeout=4000):
                email_loc.fill(account.username)
            if pwd_loc.is_visible(timeout=4000):
                pwd_loc.fill(account.password)
        except Exception:
            pass

        # Poll until login response yields auth token or timeout expires
        deadline_ms = login_timeout_seconds * 1000
        elapsed = 0
        while captured_token["token"] is None and elapsed < deadline_ms:
            page.wait_for_timeout(500)
            elapsed += 500

        cookies = browser_ctx.cookies()
        final_url = page.url
        browser.close()

    return BootedSession(
        auth_token=captured_token["token"],
        cookies=cookies,
        page_url=final_url,
    )
