"""Pluggable operator alert dispatcher (in-console audible queue + webhook + optional Twilio)."""

from __future__ import annotations

import json
import os
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any


class AlertDispatcher:
    """Stores active operator alerts for UI/audible alarm and dispatches optional external notifications."""

    def __init__(self, *, max_alerts: int = 50) -> None:
        self._lock = threading.RLock()
        self._alerts: list[dict[str, Any]] = []
        self._next_id = 1
        self._max_alerts = max_alerts

    def emit(
        self,
        event_type: str,
        title: str,
        message: str,
        *,
        severity: str = "high",
        route_code: str = "",
        client_id: int | None = None,
        reference_number: str = "",
        audible: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            alert = {
                "id": self._next_id,
                "event_type": event_type,
                "title": title,
                "message": message,
                "severity": severity,
                "route_code": route_code,
                "client_id": client_id,
                "reference_number": reference_number,
                "audible": audible,
                "acknowledged": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._next_id += 1
            self._alerts.append(alert)
            if len(self._alerts) > self._max_alerts:
                self._alerts = self._alerts[-self._max_alerts:]

        # Fire external notifications asynchronously so worker loop never blocks
        threading.Thread(target=self._dispatch_external, args=(alert,), daemon=True).start()
        return alert

    def list_alerts(self, *, unacknowledged_only: bool = False) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._alerts)
        if unacknowledged_only:
            items = [a for a in items if not a["acknowledged"]]
        return list(reversed(items))

    def acknowledge(self, alert_id: int) -> bool:
        with self._lock:
            for a in self._alerts:
                if a["id"] == alert_id:
                    a["acknowledged"] = True
                    return True
        return False

    def acknowledge_all(self) -> int:
        count = 0
        with self._lock:
            for a in self._alerts:
                if not a["acknowledged"]:
                    a["acknowledged"] = True
                    count += 1
        return count

    def _dispatch_external(self, alert: dict[str, Any]) -> None:
        webhook_url = (os.getenv("ALERT_WEBHOOK_URL") or "").strip()
        if webhook_url:
            try:
                body = json.dumps(alert).encode("utf-8")
                req = urllib.request.Request(
                    webhook_url,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=8).read()
            except Exception:
                pass

        # Optional Twilio Voice call for critical alerts (AWAITING_PAYMENT / SESSION_EXPIRED)
        tw_sid = (os.getenv("TWILIO_ACCOUNT_SID") or "").strip()
        tw_token = (os.getenv("TWILIO_AUTH_TOKEN") or "").strip()
        tw_from = (os.getenv("TWILIO_FROM_NUMBER") or "").strip()
        tw_to = (os.getenv("ALERT_PHONE_TO") or "").strip()
        if tw_sid and tw_token and tw_from and tw_to and alert["event_type"] in ("AWAITING_PAYMENT", "SESSION_EXPIRED"):
            try:
                import base64

                twiml = f"<Response><Say voice='alice'>{alert['title']}. {alert['message']}</Say></Response>"
                form = urllib.parse.urlencode({"To": tw_to, "From": tw_from, "Twiml": twiml}).encode("utf-8")
                auth = base64.b64encode(f"{tw_sid}:{tw_token}".encode("utf-8")).decode("ascii")
                req = urllib.request.Request(
                    f"https://api.twilio.com/2010-04-01/Accounts/{tw_sid}/Calls.json",
                    data=form,
                    headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=10).read()
            except Exception:
                pass
