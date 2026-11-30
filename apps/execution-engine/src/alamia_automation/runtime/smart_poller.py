"""Client-driven deduplicated Smart Poller with randomized jitter, backoff, and 401 session pause."""

from __future__ import annotations

import random
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

from alamia_automation.alerts.notifier import AlertDispatcher
from alamia_automation.queue.client_store import ClientQueueStore
from alamia_automation.runtime.booking_orchestrator import BookingOrchestrator


class SmartPoller:
    """Continuously polls only unique (route, center, category) targets derived from QUEUED clients."""

    def __init__(
        self,
        store: ClientQueueStore,
        alerts: AlertDispatcher,
        *,
        routes_provider: Callable[[], dict[str, dict[str, Any]]],
        poll_fn: Callable[[dict[str, Any], list[dict[str, Any]], str | None], dict[str, Any]],
        book_fn: Callable[[dict[str, Any], dict[str, Any], str | None], dict[str, Any]],
        log_fn: Callable[[str, str], None],
        prewarm_fn: Callable[[dict[str, Any], dict[str, Any], str | None], dict[str, Any]] | None = None,
        orchestrator: BookingOrchestrator | None = None,
    ) -> None:
        self.store = store
        self.alerts = alerts
        self._routes_provider = routes_provider
        self._poll_fn = poll_fn
        self._book_fn = book_fn
        self._prewarm_fn = prewarm_fn
        self._orchestrator = orchestrator
        self._log = log_fn
        self._prewarm_attempted_clients: set[int] = set()

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self.running: bool = False
        self.auto_book: bool = True
        self.min_interval_sec: int = 180
        self.max_interval_sec: int = 360
        self.cdp_url: str | None = None
        self.next_poll_epoch: float | None = None
        self.cycles_completed: int = 0
        self.last_cycle_at: str | None = None
        self.route_states: dict[str, dict[str, Any]] = {}

    def start(
        self,
        *,
        min_interval_sec: int = 180,
        max_interval_sec: int = 360,
        auto_book: bool = True,
        cdp_url: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if self.running:
                return self.status()
            self.min_interval_sec = max(10, int(min_interval_sec))
            self.max_interval_sec = max(self.min_interval_sec, int(max_interval_sec))
            self.auto_book = bool(auto_book)
            self.cdp_url = (cdp_url or "").strip() or None
            self.running = True
            self._stop_event.clear()
            self.next_poll_epoch = None
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        self._log(
            "info",
            f"Smart Poller started (jitter={self.min_interval_sec}-{self.max_interval_sec}s, auto_book={self.auto_book}).",
        )
        return self.status()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self.running = False
            self.next_poll_epoch = None
            self._stop_event.set()
        self._log("warning", "Smart Poller stopped by operator.")
        return self.status()

    def resume_route(self, route_code: str) -> None:
        with self._lock:
            self.route_states[route_code] = {
                "state": "ACTIVE",
                "message": "Resumed by operator",
                "backoff_factor": 1,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        self._log("info", f"Route {route_code} resumed for polling.")

    def run_single_cycle(self) -> dict[str, Any]:
        """Execute one deduplicated polling cycle across all active queued client targets."""
        routes = self._routes_provider()
        targets = self.store.get_deduplicated_poll_targets(routes)
        if not targets:
            self._log("info", "Smart Poller: 0 QUEUED clients with valid routes. Skipping poll cycle.")
            return {"targets_checked": 0, "slots_found": 0}

        # Group deduplicated targets by route_code so each route checks all its centers in one pass
        by_route: dict[str, list[dict[str, Any]]] = {}
        for t in targets:
            by_route.setdefault(t["route_code"], []).append(t)

        targets_checked = 0
        slots_found = 0

        for route_code, route_targets in by_route.items():
            if self._stop_event.is_set():
                break

            with self._lock:
                rstate = self.route_states.get(route_code) or {}
                if rstate.get("state") == "PAUSED_SESSION_EXPIRED":
                    continue

            route_entry = routes[route_code]
            service_targets = [
                {
                    "service_code": f"{t['location_code']}:{t['category_code']}:{t.get('sub_category_code', '')}",
                    "location_code": t["location_code"],
                    "category_code": t["category_code"],
                    "sub_category_code": t.get("sub_category_code", ""),
                }
                for t in route_targets
            ]

            self._log("info", f"Smart Poller checking {route_code} ({len(service_targets)} unique target(s))...")
            poll_res = self._poll_fn(route_entry, service_targets, self.cdp_url)
            targets_checked += len(service_targets)

            err_code = str(poll_res.get("error_code") or "")
            status = str(poll_res.get("status") or "")

            if err_code == "ACCOUNT_RESTRICTED_429001":
                self._log("error", f"VFS 429001 User ID restriction on {route_code}. Account quarantined for 24h.")
                self.alerts.emit(
                    "ACCOUNT_RESTRICTED_429001",
                    f"VFS 429001 Account Restricted: {route_code.upper()}",
                    str(poll_res.get("message") or f"User ID restricted (429001) on {route_code}. Account placed in 24h cooldown."),
                    severity="critical",
                    route_code=route_code,
                    audible=True,
                )
                if poll_res.get("no_healthy_accounts"):
                    with self._lock:
                        self.route_states[route_code] = {
                            "state": "PAUSED_SESSION_EXPIRED",
                            "message": "All accounts in 429001 cooldown. Add another account or wait 24h.",
                            "backoff_factor": 1,
                            "updated_at": datetime.now(timezone.utc).isoformat(),
                        }
                continue

            if err_code == "ACCOUNT_INVALID":
                with self._lock:
                    self.route_states[route_code] = {
                        "state": "PAUSED_SESSION_EXPIRED",
                        "message": "Session expired (401). Sign in again and click Resume Route.",
                        "backoff_factor": 1,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                self._log("error", f"Session expired (401) on {route_code}. Route paused pending operator sign-in.")
                self.alerts.emit(
                    "SESSION_EXPIRED",
                    f"Session Expired: {route_code.upper()}",
                    f"Portal returned 401 Unauthorized on {route_code}. Please sign in again in Chrome and resume polling.",
                    severity="critical",
                    route_code=route_code,
                    audible=True,
                )
                continue

            if err_code in ("RATE_LIMITED", "WAF_CHALLENGE"):
                with self._lock:
                    prev = int((self.route_states.get(route_code) or {}).get("backoff_factor", 1))
                    new_factor = min(prev * 2, 4)
                    self.route_states[route_code] = {
                        "state": "BACKOFF",
                        "message": f"{err_code} — backing off ({new_factor}x)",
                        "backoff_factor": new_factor,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                self._log("warning", f"{err_code} on {route_code}. Backing off ({new_factor}x).")
                continue

            with self._lock:
                self.route_states[route_code] = {
                    "state": "ACTIVE" if status == "COMPLETED" else "ERROR",
                    "message": poll_res.get("message") or "Checked cleanly",
                    "backoff_factor": 1,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }

            findings = (poll_res.get("data") or {}).get("findings") or []
            for f in findings:
                vac_code = str(f.get("vac_code") or f.get("vac_id") or "")
                cat_code = str(f.get("category_code") or f.get("app_type") or "")
                sub_code = str(f.get("sub_category_code") or "")
                earliest = str(f.get("earliest_date") or "")
                if not f.get("available"):
                    sc = f.get("status_code")
                    sc_txt = f" (HTTP {sc})" if sc else ""
                    sub_txt = f" / {sub_code}" if sub_code else ""
                    self._log("info", f"{route_code} | {vac_code} ({cat_code}{sub_txt}): No slots available{sc_txt}.")

                    # Definitive 0 slots on primary -> hand off to BookingOrchestrator for clients with authorized fallbacks
                    if self._orchestrator and self.auto_book and not f.get("error_code"):
                        queued_candidates = self.store.list_clients(status="QUEUED", route_code=route_code)
                        for cand in queued_candidates:
                            if (cand.get("location_code") or "").strip() != vac_code:
                                continue
                            if cat_code and (cand.get("category_code") or "").strip() != cat_code:
                                continue
                            if sub_code and (cand.get("sub_category_code") or "").strip() and (cand.get("sub_category_code") or "").strip() != sub_code:
                                continue
                            if not self.store.list_fallback_centers(cand["id"], authorized_for_booking_only=True):
                                continue
                            self._log(
                                "info",
                                f"Primary {vac_code} has 0 slots; evaluating authorized fallback centers for client #{cand['id']} ({cand['firstname']} {cand['surname']})...",
                            )
                            fb_res = self._orchestrator.evaluate_and_book_client(
                                route_entry,
                                cand["id"],
                                primary_result={"available": False},
                            )
                            fb_status = str(fb_res.get("status") or "")
                            if fb_status in ("STOPPED_BEFORE_PAYMENT", "COMPLETED"):
                                slots_found += 1
                                chosen_loc = str(fb_res.get("chosen_location") or vac_code)
                                self._emit_booking_outcome(route_code, chosen_loc, cand, fb_res, is_fallback=True)
                            elif fb_status == "FAILED" and fb_res.get("error_code") not in ("CIRCUIT_OPEN",):
                                err_msg = str(fb_res.get("message") or fb_res.get("error_code") or "Fallback booking failed")
                                self._log("error", f"Fallback booking failed for client #{cand['id']}: {err_msg}")
                    continue
                slots_found += 1
                self._log(
                    "success",
                    f"{route_code} | {vac_code} ({cat_code}): SLOT OPEN! Earliest={earliest or 'available'} (count={f.get('slots_count', 1)})",
                )

                matched = self.store.find_matching_client(
                    route_code,
                    vac_code,
                    cat_code,
                    sub_category_code=sub_code or None,
                    earliest_date=earliest or None,
                )
                if not matched:
                    self._log("info", f"Slot open on {route_code}/{vac_code} ({earliest}), but no QUEUED client matches date window.")
                    continue

                self.alerts.emit(
                    "SLOT_FOUND",
                    f"Slot Open: {route_code.upper()} ({vac_code})",
                    f"Available slot ({earliest or 'open'}) matched client {matched['firstname']} {matched['surname']}.",
                    severity="high",
                    route_code=route_code,
                    client_id=matched["id"],
                    audible=True,
                )

                if not self.auto_book:
                    continue

                if self._orchestrator:
                    self._log(
                        "success",
                        f"Orchestrating auto-booking for client #{matched['id']} ({matched['firstname']} {matched['surname']}) on {route_code}/{vac_code}...",
                    )
                    book_res = self._orchestrator.evaluate_and_book_client(
                        route_entry,
                        matched["id"],
                        primary_result={"available": True},
                    )
                    if book_res.get("status") == "SKIPPED":
                        continue
                    chosen_loc = str(book_res.get("chosen_location") or vac_code)
                    self._emit_booking_outcome(route_code, chosen_loc, matched, book_res, is_fallback=False)
                else:
                    if not self.store.lock_client_for_booking(matched["id"]):
                        continue

                    self._log(
                        "success",
                        f"Locked client #{matched['id']} ({matched['firstname']} {matched['surname']}) for auto-booking on {route_code}/{vac_code}...",
                    )
                    book_res = self._book_fn(route_entry, matched, self.cdp_url)
                    b_status = str(book_res.get("status") or "")
                    ref_no = str((book_res.get("data") or {}).get("reference_number") or "")

                    if b_status == "STOPPED_BEFORE_PAYMENT":
                        self.store.update_status(matched["id"], "AWAITING_PAYMENT", reference_number=ref_no, last_error="")
                    elif b_status == "COMPLETED":
                        self.store.update_status(matched["id"], "BOOKED", reference_number=ref_no, last_error="")
                    else:
                        err_msg = str(book_res.get("message") or book_res.get("error_code") or "Booking failed")
                        self.store.update_status(matched["id"], "FAILED", last_error=err_msg)
                    self._emit_booking_outcome(route_code, vac_code, matched, book_res, is_fallback=False)

            # Opportunistic URN pre-warming for top QUEUED client when session is healthy & no slots dropped yet
            if self._prewarm_fn and status == "COMPLETED" and slots_found == 0:
                top_client = route_targets[0]["clients"][0] if route_targets and route_targets[0].get("clients") else None
                if (
                    top_client
                    and not top_client.get("prewarmed_urn")
                    and top_client["id"] not in self._prewarm_attempted_clients
                ):
                    self._prewarm_attempted_clients.add(top_client["id"])
                    try:
                        pw_res = self._prewarm_fn(route_entry, top_client, self.cdp_url)
                        pw_data = pw_res.get("data") or {}
                        if pw_data.get("armed") and pw_data.get("urn"):
                            self.store.set_prewarmed_urn(top_client["id"], str(pw_data["urn"]))
                            self._log(
                                "success",
                                f"Pre-warmed URN for {top_client['firstname']} {top_client['surname']} on {route_code} (ARMED for <1s strike).",
                            )
                        else:
                            self._log(
                                "info",
                                f"Pre-warm deferred on {route_code} ({pw_data.get('reason', 'not_armed')}); will submit applicant JSON on slot drop.",
                            )
                    except Exception as exc:
                        self._log("info", f"Pre-warm skipped on {route_code}: {exc}")

        with self._lock:
            self.cycles_completed += 1
            self.last_cycle_at = datetime.now(timezone.utc).isoformat()
        return {"targets_checked": targets_checked, "slots_found": slots_found}

    def _emit_booking_outcome(
        self,
        route_code: str,
        chosen_loc: str,
        client: dict[str, Any],
        book_res: dict[str, Any],
        *,
        is_fallback: bool,
    ) -> None:
        b_status = str(book_res.get("status") or "")
        ref_no = str((book_res.get("data") or {}).get("reference_number") or "")
        loc_note = f"{chosen_loc} (FALLBACK)" if is_fallback else chosen_loc

        if b_status == "STOPPED_BEFORE_PAYMENT":
            self.alerts.emit(
                "AWAITING_PAYMENT",
                f"Payment Required: {client['firstname']} {client['surname']}",
                f"Slot secured on {route_code.upper()} ({loc_note}). Ref: {ref_no or 'see browser'}. Complete payment in Chrome now.",
                severity="critical",
                route_code=route_code,
                client_id=client["id"],
                reference_number=ref_no,
                audible=True,
            )
            self._log("success", f"Client #{client['id']} reached PAYMENT HANDOFF at {loc_note} (Ref: {ref_no}).")
        elif b_status == "COMPLETED":
            self.alerts.emit(
                "BOOKING_CONFIRMED",
                f"Booking Confirmed: {client['firstname']} {client['surname']}",
                f"Appointment confirmed on {route_code.upper()} ({loc_note}, Ref: {ref_no}).",
                severity="high",
                route_code=route_code,
                client_id=client["id"],
                reference_number=ref_no,
                audible=True,
            )
            self._log("success", f"Client #{client['id']} BOOKED at {loc_note} (Ref: {ref_no}).")
        else:
            err_msg = str(book_res.get("message") or book_res.get("error_code") or "Booking failed")
            self._log("error", f"Booking failed for client #{client['id']} at {loc_note}: {err_msg}")

    def _loop(self) -> None:
        try:
            while not self._stop_event.is_set():
                try:
                    self.run_single_cycle()
                except Exception as exc:
                    self._log("error", f"Smart Poller cycle error: {exc}")

                if self._stop_event.is_set():
                    break

                with self._lock:
                    max_backoff = max(
                        (int(v.get("backoff_factor", 1)) for v in self.route_states.values()),
                        default=1,
                    )
                wait_sec = random.uniform(self.min_interval_sec, self.max_interval_sec) * max_backoff
                with self._lock:
                    self.next_poll_epoch = time.time() + wait_sec
                self._log("info", f"Next randomized poll in {int(wait_sec)}s.")
                self._stop_event.wait(timeout=wait_sec)
        finally:
            with self._lock:
                self.running = False
                self.next_poll_epoch = None

    def status(self) -> dict[str, Any]:
        with self._lock:
            now = time.time()
            remaining = max(0, int(self.next_poll_epoch - now)) if self.next_poll_epoch else None
            routes = self._routes_provider()
            dedup = self.store.get_deduplicated_poll_targets(routes)
            return {
                "running": self.running,
                "auto_book": self.auto_book,
                "min_interval_sec": self.min_interval_sec,
                "max_interval_sec": self.max_interval_sec,
                "seconds_until_next_poll": remaining,
                "cycles_completed": self.cycles_completed,
                "last_cycle_at": self.last_cycle_at,
                "route_states": dict(self.route_states),
                "active_poll_targets": [
                    {
                        "route_code": t["route_code"],
                        "location_code": t["location_code"],
                        "category_code": t["category_code"],
                        "sub_category_code": t.get("sub_category_code", ""),
                        "queued_clients": len(t["client_ids"]),
                    }
                    for t in dedup
                ],
            }
