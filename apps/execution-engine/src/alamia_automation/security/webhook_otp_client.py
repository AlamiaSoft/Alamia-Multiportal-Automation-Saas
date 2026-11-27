"""HTTP polling client for fetching SMS/Email OTPs from an external OTP webhook service."""

from __future__ import annotations

import time
from typing import Any, Callable

from alamia_automation.security.otp_provider import extract_otp_from_text


def build_webhook_otp_fetcher(
    poll_url: str,
    *,
    api_token: str | None = None,
    timeout_seconds: int = 90,
    poll_interval_seconds: float = 3.0,
    http_get: Callable[..., Any] | None = None,
) -> Callable[[str], str | None]:
    """Build a callback compatible with WebhookOtpProvider.

    Polls `poll_url` (e.g. https://keportal.alamiaconnect.com/api/otp/latest?account_id=...)
    and extracts an OTP code from standard JSON keys (`otp`, `otp_code`, `code`, `message`, `body`).
    """
    if http_get is None:
        import requests
        http_get = requests.get

    headers: dict[str, str] = {"Accept": "application/json"}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"

    def _fetch(account_id: str) -> str | None:
        deadline = time.monotonic() + max(1, timeout_seconds)
        sep = "&" if "?" in poll_url else "?"
        target_url = f"{poll_url}{sep}account_id={account_id}"

        while True:
            try:
                res = http_get(target_url, headers=headers, timeout=15)
                if int(getattr(res, "status_code", 0)) == 200:
                    data = res.json()
                    if isinstance(data, dict):
                        for key in ("otp_code", "otp", "code"):
                            val = data.get(key)
                            if val and str(val).strip():
                                return str(val).strip()
                        for key in ("message", "body", "text"):
                            extracted = extract_otp_from_text(str(data.get(key, "")))
                            if extracted:
                                return extracted
            except Exception:
                pass

            if time.monotonic() >= deadline:
                return None
            time.sleep(min(poll_interval_seconds, max(0.05, deadline - time.monotonic())))

    return _fetch
