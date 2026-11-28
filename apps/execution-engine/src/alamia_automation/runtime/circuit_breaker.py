"""Per-portal rate-limit & 429001 circuit breaker to protect agency accounts and IPs."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Any


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PortalCircuitBreaker:
    """Tracks per-route consecutive rate-limit/WAF/429001 events and opens a timed circuit."""

    def __init__(self, *, failure_threshold: int = 3, default_open_seconds: int = 600) -> None:
        self._lock = threading.RLock()
        self._failure_threshold = max(1, int(failure_threshold))
        self._default_open_seconds = max(30, int(default_open_seconds))
        self._routes: dict[str, dict[str, Any]] = {}

    def is_open(self, route_code: str) -> bool:
        with self._lock:
            entry = self._routes.get(route_code)
            if not entry or not entry.get("open_until"):
                return False
            if _utc_now() >= entry["open_until"]:
                entry["open_until"] = None
                entry["consecutive_failures"] = 0
                entry["state"] = "CLOSED"
                return False
            return True

    def record_success(self, route_code: str) -> None:
        with self._lock:
            self._routes[route_code] = {
                "state": "CLOSED",
                "consecutive_failures": 0,
                "open_until": None,
                "reason": "",
            }

    def record_failure(self, route_code: str, error_code: str, *, open_seconds: int | None = None) -> bool:
        """Record a portal failure. Returns True if the circuit is now OPEN."""
        with self._lock:
            entry = self._routes.setdefault(
                route_code,
                {"state": "CLOSED", "consecutive_failures": 0, "open_until": None, "reason": ""},
            )
            entry["consecutive_failures"] = int(entry["consecutive_failures"]) + 1
            entry["reason"] = error_code

            # Immediate circuit trip on 429001 User ID restriction; threshold-based on 429/403
            should_open = (
                error_code == "ACCOUNT_RESTRICTED_429001"
                or entry["consecutive_failures"] >= self._failure_threshold
            )
            if should_open:
                dur = open_seconds if open_seconds is not None else self._default_open_seconds
                entry["open_until"] = _utc_now() + timedelta(seconds=dur)
                entry["state"] = "OPEN"
                return True
            return False

    def reset(self, route_code: str) -> None:
        self.record_success(route_code)

    def snapshot(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            out: dict[str, dict[str, Any]] = {}
            for rc, entry in self._routes.items():
                open_until = entry.get("open_until")
                out[rc] = {
                    "state": "OPEN" if self.is_open(rc) else "CLOSED",
                    "consecutive_failures": entry.get("consecutive_failures", 0),
                    "reason": entry.get("reason", ""),
                    "open_until": open_until.isoformat() if open_until else None,
                }
            return out
