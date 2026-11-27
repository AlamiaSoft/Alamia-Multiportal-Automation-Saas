"""Pluggable, consent-gated OTP retrieval subsystem.

Supports:
1. AuthorizedEmailOtpProvider: polls the operator's/agency's own authorized IMAP inbox
   (strictly requires explicit otp_auto_retrieval_consented=True + sender allowlist).
2. WebhookOtpProvider: polls a callback/callable fed by SMS/email webhook forwarders.
3. ManualHitlOtpProvider: escalates cleanly to an authorized human operator.
4. CompositeOtpResolver: tries configured retrieval_priority in order with graceful fallback.
"""

from __future__ import annotations

import email
import imaplib
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from alamia_automation.capabilities.models import ConsentRequiredError, OtpRetrievalTimeoutError
from alamia_automation.context.portal_context import AccountMaterial, OtpPolicy

OTP_CODE_PATTERNS = (
    re.compile(r"(?:otp|verification\s*code|one[\s-]*time\s*(?:password|code)|passcode)[^\d]{0,24}(\d{4,8})\b", re.IGNORECASE),
    re.compile(r"\b(\d{6})\b"),
)


@dataclass(frozen=True)
class OtpResolution:
    code: str
    source: str  # authorized_email | webhook | manual_hitl
    received_at: str
    sender: str | None = None


def extract_otp_from_text(text: str) -> str | None:
    for pattern in OTP_CODE_PATTERNS:
        match = pattern.search(text or "")
        if match:
            return match.group(1)
    return None


class OtpProvider(ABC):
    mode: str = "base"

    @abstractmethod
    def retrieve_otp(
        self,
        account: AccountMaterial,
        policy: OtpPolicy,
        *,
        requested_at: datetime,
    ) -> OtpResolution | None:
        """Attempt to retrieve an OTP code; return None if unavailable within budget."""


class AuthorizedEmailOtpProvider(OtpProvider):
    """Fetches OTP codes from a user-consented IMAP mailbox (TLS)."""

    mode = "authorized_email"

    def __init__(
        self,
        imap_factory: Callable[[str, int], imaplib.IMAP4_SSL] = imaplib.IMAP4_SSL,
        poll_interval_seconds: float = 3.0,
    ) -> None:
        self._imap_factory = imap_factory
        self._poll_interval = poll_interval_seconds

    def retrieve_otp(
        self,
        account: AccountMaterial,
        policy: OtpPolicy,
        *,
        requested_at: datetime,
    ) -> OtpResolution | None:
        if policy.user_consent_required and not account.otp_auto_retrieval_consented:
            raise ConsentRequiredError(
                "Automated email OTP retrieval blocked: user has not consented (otp_auto_retrieval_consented=False)."
            )

        if not (account.email_imap_host and account.email_username and account.email_password):
            return None

        deadline = time.monotonic() + max(1, policy.timeout_seconds)
        allowlist = tuple(s.lower() for s in policy.sender_allowlist)

        while True:
            code, sender = self._poll_once(account, allowlist, requested_at)
            if code:
                return OtpResolution(
                    code=code,
                    source=self.mode,
                    received_at=datetime.now(timezone.utc).isoformat(),
                    sender=sender,
                )
            if time.monotonic() >= deadline:
                return None
            time.sleep(min(self._poll_interval, max(0.05, deadline - time.monotonic())))

    def _poll_once(
        self,
        account: AccountMaterial,
        allowlist: tuple[str, ...],
        requested_at: datetime,
    ) -> tuple[str | None, str | None]:
        conn = self._imap_factory(account.email_imap_host or "", account.email_imap_port)
        try:
            conn.login(account.email_username or "", account.email_password or "")
            conn.select("INBOX")
            status, data = conn.search(None, "UNSEEN")
            if status != "OK" or not data or not data[0]:
                return None, None

            msg_ids = data[0].split()
            for msg_id in reversed(msg_ids[-10:]):
                fetch_status, msg_data = conn.fetch(msg_id, "(RFC822)")
                if fetch_status != "OK" or not msg_data:
                    continue
                raw_bytes = None
                for part in msg_data:
                    if isinstance(part, tuple) and len(part) >= 2 and isinstance(part[1], (bytes, bytearray)):
                        raw_bytes = bytes(part[1])
                        break
                if not raw_bytes:
                    continue

                parsed = email.message_from_bytes(raw_bytes)
                sender = str(parsed.get("From", ""))
                if allowlist and not any(allowed in sender.lower() for allowed in allowlist):
                    continue

                body_parts = [str(parsed.get("Subject", ""))]
                if parsed.is_multipart():
                    for sub in parsed.walk():
                        if sub.get_content_type() in ("text/plain", "text/html"):
                            payload = sub.get_payload(decode=True)
                            if payload:
                                body_parts.append(payload.decode("utf-8", errors="ignore"))
                else:
                    payload = parsed.get_payload(decode=True)
                    if payload:
                        body_parts.append(payload.decode("utf-8", errors="ignore"))

                code = extract_otp_from_text("\n".join(body_parts))
                if code:
                    return code, sender
            return None, None
        finally:
            try:
                conn.logout()
            except Exception:
                pass


class WebhookOtpProvider(OtpProvider):
    """Polls an injected webhook/control-plane callback for SMS or forwarded email OTPs."""

    mode = "webhook"

    def __init__(self, fetch_callback: Callable[[str], str | None]) -> None:
        self._fetch_callback = fetch_callback

    def retrieve_otp(
        self,
        account: AccountMaterial,
        policy: OtpPolicy,
        *,
        requested_at: datetime,
    ) -> OtpResolution | None:
        code = self._fetch_callback(account.account_id)
        if code:
            return OtpResolution(
                code=str(code).strip(),
                source=self.mode,
                received_at=datetime.now(timezone.utc).isoformat(),
            )
        return None


class ManualHitlOtpProvider(OtpProvider):
    """Escalates OTP entry to an authorized human operator (UI/PWA callback)."""

    mode = "manual_hitl"

    def __init__(self, prompt_callback: Callable[[str], str | None] | None = None) -> None:
        self._prompt_callback = prompt_callback

    def retrieve_otp(
        self,
        account: AccountMaterial,
        policy: OtpPolicy,
        *,
        requested_at: datetime,
    ) -> OtpResolution | None:
        if not self._prompt_callback:
            return None
        code = self._prompt_callback(account.account_id)
        if code:
            return OtpResolution(
                code=str(code).strip(),
                source=self.mode,
                received_at=datetime.now(timezone.utc).isoformat(),
            )
        return None


class CompositeOtpResolver:
    """Resolves OTPs across providers in policy.retrieval_priority order with safe HITL fallback."""

    def __init__(self, providers: list[OtpProvider]) -> None:
        self._by_mode = {p.mode: p for p in providers}

    def resolve(
        self,
        account: AccountMaterial,
        policy: OtpPolicy,
        *,
        requested_at: datetime | None = None,
    ) -> OtpResolution:
        req_ts = requested_at or datetime.now(timezone.utc)
        last_consent_error: ConsentRequiredError | None = None

        for mode in policy.retrieval_priority:
            provider = self._by_mode.get(mode)
            if not provider:
                continue
            try:
                resolution = provider.retrieve_otp(account, policy, requested_at=req_ts)
                if resolution and resolution.code:
                    return resolution
            except ConsentRequiredError as exc:
                last_consent_error = exc
                # Gracefully fall through to next mode (e.g. manual_hitl)
                continue

        if last_consent_error:
            raise last_consent_error
        raise OtpRetrievalTimeoutError("No OTP provider returned a verification code before timeout.")
