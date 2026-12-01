"""Optional Zero-Domain IMAP-to-Webhook OTP Bridge for Free Gmail Accounts.

Watches N Gmail accounts over IMAP TLS (using Google 16-char App Passwords) and
forwards VFS Global OTP emails to Alamia Control Plane's unified webhook:
    POST {ALAMIA_CONTROL_PLANE_URL}/api/v1/webhooks/otp/inbound

Usage:
    Set env vars:
      ALAMIA_CONTROL_PLANE_URL=http://127.0.0.1:8000
      ALAMIA_OTP_WEBHOOK_SECRET=...
      ALAMIA_TENANT_ID=kamal-express
      ALAMIA_IMAP_ACCOUNTS_JSON='[{"email":"jp1@gmail.com","app_password":"xxxx xxxx xxxx xxxx"}]'
    Run:
      python tools/scripts/imap_otp_bridge.py

Zero-PII rule: Never logs raw OTP codes or passwords.
"""

from __future__ import annotations

import email
import imaplib
import json
import os
import re
import time
from datetime import datetime, timezone
from email.header import decode_header
from typing import Any

import requests


def _decode_str(raw: str | None) -> str:
    if not raw:
        return ""
    parts = decode_header(raw)
    out: list[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            out.append(str(chunk))
    return "".join(out)


def _extract_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            if ctype in ("text/plain", "text/html") and "attachment" not in str(part.get("Content-Disposition") or ""):
                payload = part.get_payload(decode=True)
                if payload:
                    text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                    if ctype == "text/html":
                        text = re.sub(r"<[^>]+>", " ", text)
                    return re.sub(r"\s+", " ", text).strip()
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            text = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
            return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
    return ""


def poll_mailbox_once(
    account: dict[str, str],
    seen_uids: set[str],
    *,
    webhook_url: str,
    webhook_secret: str,
    tenant_id: str,
) -> int:
    addr = account["email"].strip().lower()
    password = account["app_password"].replace(" ", "").strip()
    host = account.get("imap_host", "imap.gmail.com")
    forwarded = 0

    with imaplib.IMAP4_SSL(host, 993) as client:
        client.login(addr, password)
        client.select("INBOX")
        typ, data = client.uid("search", None, '(UNSEEN FROM "vfs")')
        if typ != "OK" or not data or not data[0]:
            return 0
        for uid_bytes in data[0].split()[-5:]:
            uid = uid_bytes.decode("ascii", errors="ignore")
            key = f"{addr}:{uid}"
            if key in seen_uids:
                continue
            seen_uids.add(key)
            ftyp, msg_data = client.uid("fetch", uid_bytes, "(BODY.PEEK[])")
            if ftyp != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            sender = _decode_str(msg.get("From"))
            subject = _decode_str(msg.get("Subject"))
            body = _extract_body(msg)[:4000]
            payload: dict[str, Any] = {
                "tenant_id": tenant_id,
                "channel": "email",
                "recipient": addr,
                "sender": sender[:180],
                "subject": subject[:200],
                "body": body,
                "received_at": datetime.now(timezone.utc).isoformat(),
            }
            resp = requests.post(
                webhook_url,
                json=payload,
                headers={
                    "Accept": "application/json",
                    "X-Alamia-Webhook-Secret": webhook_secret,
                },
                timeout=10,
            )
            if resp.ok:
                forwarded += 1
                print(f"[OTP-BRIDGE] Forwarded VFS email for {addr} -> HTTP {resp.status_code}")
            else:
                print(f"[OTP-BRIDGE] Failed forwarding for {addr}: HTTP {resp.status_code}")
    return forwarded


def main() -> None:
    base_url = os.getenv("ALAMIA_CONTROL_PLANE_URL", "http://127.0.0.1:8000").rstrip("/")
    webhook_url = f"{base_url}/api/v1/webhooks/otp/inbound"
    webhook_secret = os.getenv("ALAMIA_OTP_WEBHOOK_SECRET", "")
    tenant_id = os.getenv("ALAMIA_TENANT_ID", "kamal-express")
    raw_accounts = os.getenv("ALAMIA_IMAP_ACCOUNTS_JSON", "[]")
    accounts = json.loads(raw_accounts)
    if not accounts:
        raise SystemExit("Set ALAMIA_IMAP_ACCOUNTS_JSON with at least one Gmail account.")

    interval = float(os.getenv("ALAMIA_IMAP_POLL_SECONDS", "4"))
    seen_uids: set[str] = set()
    print(f"[OTP-BRIDGE] Watching {len(accounts)} Gmail mailbox(es) -> {webhook_url}")
    while True:
        for acct in accounts:
            try:
                poll_mailbox_once(
                    acct,
                    seen_uids,
                    webhook_url=webhook_url,
                    webhook_secret=webhook_secret,
                    tenant_id=tenant_id,
                )
            except Exception as exc:
                print(f"[OTP-BRIDGE] Error on {acct.get('email', '?')}: {exc}")
        time.sleep(interval)


if __name__ == "__main__":
    main()
