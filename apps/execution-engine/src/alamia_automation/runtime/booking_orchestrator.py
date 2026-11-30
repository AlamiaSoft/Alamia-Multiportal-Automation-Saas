"""BookingOrchestrator — separates client-specific booking authorization from availability polling.

Responsibilities:
- Evaluates each client's ordered center preferences (primary -> normalized `client_fallback_centers`).
- Enforces explicit `enabled=1` and `allow_booking=1` consent per fallback center (instant revocation).
- Evaluates fallback ONLY after definitive `NO_SLOTS_AVAILABLE` on primary (never on timeout, CAPTCHA, or 429001).
- Enforces PortalCircuitBreaker on 429001/rate-limits and atomic idempotency lock (`lock_client_for_booking`).
- Writes immutable audit rows into `fallback_audit_events`.
"""

from __future__ import annotations

from typing import Any, Callable

from alamia_automation.alerts.notifier import AlertDispatcher
from alamia_automation.browser.vfs_ui_booker import resolve_appointment_path
from alamia_automation.queue.client_store import ClientQueueStore
from alamia_automation.runtime.circuit_breaker import PortalCircuitBreaker


class BookingOrchestrator:
    """Authorization-aware booking orchestrator separated cleanly from SmartPoller."""

    def __init__(
        self,
        store: ClientQueueStore,
        circuit_breaker: PortalCircuitBreaker,
        alerts: AlertDispatcher,
        *,
        check_availability_fn: Callable[[dict[str, Any], str, str, str], dict[str, Any]],
        book_fn: Callable[[dict[str, Any], dict[str, Any], str], dict[str, Any]],
        enforce_verified_path: bool = True,
    ) -> None:
        self.store = store
        self.circuit_breaker = circuit_breaker
        self.alerts = alerts
        self._check_availability = check_availability_fn
        self._book = book_fn
        self.enforce_verified_path = enforce_verified_path

    def evaluate_and_book_client(
        self,
        route_entry: dict[str, Any],
        client_id: int,
        *,
        primary_result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        client = self.store.get_client(client_id)
        if not client:
            return {"status": "FAILED", "error_code": "CLIENT_NOT_FOUND", "message": f"Client #{client_id} not found."}

        route_code = str(client.get("route_code") or "").strip()
        primary_loc = str(client.get("location_code") or "").strip()
        cat_code = str(client.get("category_code") or "").strip()
        sub_code = str(client.get("sub_category_code") or "").strip()

        if not route_code or not primary_loc or not cat_code:
            return {"status": "FAILED", "error_code": "CLIENT_CONFIG_INCOMPLETE", "message": "Client missing route/center/category."}

        # Idempotency guard: never double-book a client that is already BOOKING / AWAITING_PAYMENT / BOOKED
        if client["status"] != "QUEUED":
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "SKIPPED_IDEMPOTENCY", f"status={client['status']}")
            return {"status": "SKIPPED", "error_code": "ALREADY_LOCKED", "message": f"Client #{client_id} status is {client['status']}."}

        if self.circuit_breaker.is_open(route_code):
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "BLOCKED_CIRCUIT_OPEN", "Portal circuit breaker open")
            return {"status": "FAILED", "error_code": "CIRCUIT_OPEN", "message": f"Circuit breaker open for {route_code}."}

        # Step 1: Check PRIMARY center first (or reuse pre-fetched SmartPoller primary finding)
        primary_res = primary_result if primary_result is not None else self._check_availability(route_entry, primary_loc, cat_code, sub_code)
        p_err = str(primary_res.get("error_code") or "")

        if p_err == "ACCOUNT_RESTRICTED_429001":
            self.circuit_breaker.record_failure(route_code, "ACCOUNT_RESTRICTED_429001")
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "CIRCUIT_TRIPPED", "429001 on primary")
            self.alerts.emit("ACCOUNT_RESTRICTED_429001", f"429001 on {route_code}", "Circuit breaker opened.", severity="critical", route_code=route_code)
            return {"status": "FAILED", "error_code": "ACCOUNT_RESTRICTED_429001", "message": "Circuit breaker tripped on 429001."}

        if p_err in ("CAPTCHA_REQUIRED", "HITL_REQUIRED"):
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "PAUSED_HITL", p_err)
            return {"status": "ESCALATED_HITL", "error_code": p_err, "message": "Paused for human verification on primary."}

        if p_err in ("TIMEOUT", "RUNTIME_ERROR", "WAF_CHALLENGE", "RATE_LIMITED"):
            # Never interpret timeouts or transient errors as zero slots!
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "ABORT_PRIMARY_ERROR", p_err)
            return {"status": "FAILED", "error_code": p_err, "message": f"Primary check errored ({p_err}); fallback not triggered."}

        if primary_res.get("available"):
            self.circuit_breaker.record_success(route_code)
            return self._attempt_locked_booking(route_entry, client, primary_loc, decision="BOOK_PRIMARY")

        # Definitive NO_SLOTS_AVAILABLE on primary -> evaluate explicitly authorized fallbacks in priority order
        self.store.record_fallback_audit(client_id, route_code, primary_loc, "PRIMARY_NO_SLOTS", "Definitive 0 slots on primary")
        fallbacks = self.store.list_fallback_centers(client_id, authorized_for_booking_only=True)
        if not fallbacks:
            self.store.record_fallback_audit(client_id, route_code, primary_loc, "STOP_NO_AUTHORIZED_FALLBACK", "No enabled+allow_booking fallback")
            return {"status": "NO_SLOTS", "error_code": "NO_SLOTS_AVAILABLE", "message": "No slots on primary and no authorized fallback."}

        for fb in fallbacks:
            fb_loc = fb["location_code"]
            # Re-verify consent right before checking/booking (handles mid-queue revocation)
            live_fbs = {x["location_code"] for x in self.store.list_fallback_centers(client_id, authorized_for_booking_only=True)}
            if fb_loc not in live_fbs:
                self.store.record_fallback_audit(client_id, route_code, fb_loc, "SKIPPED_CONSENT_REVOKED", "Consent revoked")
                continue

            fb_res = self._check_availability(route_entry, fb_loc, cat_code, sub_code)
            fb_err = str(fb_res.get("error_code") or "")
            if fb_err == "ACCOUNT_RESTRICTED_429001":
                self.circuit_breaker.record_failure(route_code, "ACCOUNT_RESTRICTED_429001")
                self.store.record_fallback_audit(client_id, route_code, fb_loc, "CIRCUIT_TRIPPED", "429001 on fallback")
                return {"status": "FAILED", "error_code": "ACCOUNT_RESTRICTED_429001", "message": "Circuit breaker tripped on fallback."}
            if fb_err in ("CAPTCHA_REQUIRED", "HITL_REQUIRED"):
                self.store.record_fallback_audit(client_id, route_code, fb_loc, "PAUSED_HITL", fb_err)
                return {"status": "ESCALATED_HITL", "error_code": fb_err, "message": "Paused for HITL on fallback."}
            if fb_res.get("available"):
                return self._attempt_locked_booking(route_entry, client, fb_loc, decision="BOOK_AUTHORIZED_FALLBACK")
            self.store.record_fallback_audit(client_id, route_code, fb_loc, "FALLBACK_NO_SLOTS", "0 slots on fallback")

        return {"status": "NO_SLOTS", "error_code": "NO_SLOTS_AVAILABLE", "message": "No slots on primary or authorized fallbacks."}

    def _attempt_locked_booking(
        self,
        route_entry: dict[str, Any],
        client: dict[str, Any],
        chosen_location: str,
        *,
        decision: str,
    ) -> dict[str, Any]:
        client_id = client["id"]
        route_code = client["route_code"]
        rc = (route_entry.get("raw") or {}).get("route_config") or {}
        if rc.get("appointment_paths"):
            path_entry = resolve_appointment_path(
                rc,
                chosen_location,
                str(client.get("category_code") or ""),
                str(client.get("sub_category_code") or ""),
            )
            if path_entry and str(path_entry.get("status") or "").upper() == "UNAVAILABLE":
                self.store.record_fallback_audit(client_id, route_code, chosen_location, "SKIPPED_PATH_UNAVAILABLE", "Path marked UNAVAILABLE")
                return {"status": "FAILED", "error_code": "PATH_UNAVAILABLE", "message": f"Path at {chosen_location} is UNAVAILABLE."}
            if self.enforce_verified_path and (not path_entry or not path_entry.get("bookable")):
                p_status = str((path_entry or {}).get("status") or "UNTRACKED")
                self.store.record_fallback_audit(client_id, route_code, chosen_location, "SKIPPED_PATH_NOT_VERIFIED", f"status={p_status}")
                return {"status": "FAILED", "error_code": "PATH_NOT_VERIFIED", "message": f"Path at {chosen_location} is not bookable (status={p_status})."}

        if not self.store.lock_client_for_booking(client_id):
            self.store.record_fallback_audit(client_id, route_code, chosen_location, "BLOCKED_DUPLICATE_LOCK", "Concurrent lock prevented")
            return {"status": "SKIPPED", "error_code": "ALREADY_LOCKED", "message": "Duplicate booking prevented by atomic lock."}

        self.store.record_fallback_audit(client_id, route_code, chosen_location, decision, f"Locked for booking at {chosen_location}")
        book_res = self._book(route_entry, client, chosen_location)
        b_status = str(book_res.get("status") or "")
        ref_no = str((book_res.get("data") or {}).get("reference_number") or "")

        if b_status == "STOPPED_BEFORE_PAYMENT":
            self.store.update_status(client_id, "AWAITING_PAYMENT", reference_number=ref_no, last_error="")
        elif b_status == "COMPLETED":
            self.store.update_status(client_id, "BOOKED", reference_number=ref_no, last_error="")
        else:
            self.store.update_status(client_id, "FAILED", last_error=str(book_res.get("message") or ""))
        book_res["chosen_location"] = chosen_location
        return book_res
