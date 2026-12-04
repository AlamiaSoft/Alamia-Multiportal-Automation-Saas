"""HTTP polling client for fetching Email/SMS OTPs from Alamia Control Plane or external OTP webhook."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlencode

from alamia_automation.security.otp_provider import extract_otp_from_text


def build_webhook_otp_fetcher(
    poll_url: str,
    *,
    api_token: str | None = None,
    recipient: str | None = None,
    route_code: str | None = None,
    lease_id: str | None = None,
    channel: str | None = None,
    card_last4: str | None = None,
    purpose: str | None = None,
    since_iso: str | None = None,
    timeout_seconds: int = 90,
    poll_interval_seconds: float = 3.0,
    http_get: Callable[..., Any] | None = None,
    abort_event: Any = None,
) -> Callable[[str], str | None]:
    """Build a callback compatible with WebhookOtpProvider.

    Polls `poll_url` (e.g. http://127.0.0.1:8000/api/v1/otp/latest) passing recipient
    (portal account email/phone), route_code (matching VFS Website: URL discriminator),
    and since timestamp so stale or cross-country OTPs are never consumed.
    """
    if http_get is None:
        import requests
        http_get = requests.get

    headers: dict[str, str] = {"Accept": "application/json"}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"

    def _fetch(account_id: str) -> str | None:
        deadline = time.monotonic() + max(1, timeout_seconds)
        effective_since = since_iso or datetime.now(timezone.utc).isoformat()
        params: dict[str, str] = {
            "account_id": account_id,
            "recipient": (recipient or account_id).strip(),
            "since": effective_since,
        }
        if route_code:
            params["route_code"] = route_code
        if lease_id:
            params["lease_id"] = lease_id
        if channel:
            params["channel"] = channel
        if card_last4:
            params["card_last4"] = card_last4
        if purpose:
            params["purpose"] = purpose

        sep = "&" if "?" in poll_url else "?"
        target_url = f"{poll_url}{sep}{urlencode(params)}"

        while True:
            if abort_event is not None and abort_event.is_set():
                return None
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

            if abort_event is not None and abort_event.is_set():
                return None
            if time.monotonic() >= deadline:
                return None
            sleep_s = min(poll_interval_seconds, max(0.05, deadline - time.monotonic()))
            if abort_event is not None:
                if abort_event.wait(timeout=sleep_s):
                    return None
            else:
                time.sleep(sleep_s)

    return _fetch
