"""All 11 required Multi-Center Fallback & BookingOrchestrator E2E tests (deterministic mocks)."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))

from alamia_automation.alerts.notifier import AlertDispatcher
from alamia_automation.queue.client_store import ClientQueueStore
from alamia_automation.runtime.booking_orchestrator import BookingOrchestrator
from alamia_automation.runtime.circuit_breaker import PortalCircuitBreaker

FAKE_ROUTE = {"raw": {"route_code": "vfs-pk-jp"}}


def _make_client(store: ClientQueueStore, passport: str, loc: str = "JPIA") -> dict[str, Any]:
    return store.create_client({
        "firstname": "TEST",
        "surname": passport,
        "dateofbirth": "1992-05-14",
        "gender": "M",
        "nationality": "PK",
        "passportnumber": passport,
        "passport_expiry": "2032-05-14",
        "email": f"{passport.lower()}@example.test",
        "phone_prefix": "+92",
        "phone_number": "3001234567",
        "route_code": "vfs-pk-jp",
        "location_code": loc,
        "category_code": "SHORT_STAY",
        "sub_category_code": "Short Stay - Business",
    })


def run_tests() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        db = Path(tmpdir) / "orch.db"
        store = ClientQueueStore(db)
        cb = PortalCircuitBreaker(failure_threshold=2, default_open_seconds=600)
        alerts = AlertDispatcher()

        checked_log: list[str] = []
        booked_log: list[tuple[int, str]] = []
        avail_map: dict[str, dict[str, Any]] = {}

        def check_fn(route_entry: dict[str, Any], loc: str, cat: str, sub: str) -> dict[str, Any]:
            checked_log.append(loc)
            return dict(avail_map.get(loc, {"available": False}))

        def book_fn(route_entry: dict[str, Any], client: dict[str, Any], loc: str) -> dict[str, Any]:
            booked_log.append((client["id"], loc))
            return {"status": "STOPPED_BEFORE_PAYMENT", "data": {"reference_number": f"REF-{loc}-{client['id']}"}}

        orch = BookingOrchestrator(store, cb, alerts, check_availability_fn=check_fn, book_fn=book_fn)

        # 1. Primary has slots -> NEVER checks fallback for booking
        c1 = _make_client(store, "P0000001", "JPIA")
        store.add_fallback_center(c1["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        checked_log.clear(); booked_log.clear()
        avail_map = {"JPIA": {"available": True}, "JAPB": {"available": True}}
        r1 = orch.evaluate_and_book_client(FAKE_ROUTE, c1["id"])
        assert r1["status"] == "STOPPED_BEFORE_PAYMENT" and r1["chosen_location"] == "JPIA"
        assert checked_log == ["JPIA"]
        print("[PASS] 1/11 Primary has slots -> never checked fallback")

        # 2. Primary has zero slots -> checks authorized fallback and books
        c2 = _make_client(store, "P0000002", "JPIA")
        store.add_fallback_center(c2["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        checked_log.clear(); booked_log.clear()
        avail_map = {"JPIA": {"available": False}, "JAPB": {"available": True}}
        r2 = orch.evaluate_and_book_client(FAKE_ROUTE, c2["id"])
        assert r2["status"] == "STOPPED_BEFORE_PAYMENT" and r2["chosen_location"] == "JAPB"
        assert checked_log == ["JPIA", "JAPB"]
        print("[PASS] 2/11 Primary 0 slots -> booked at authorized fallback JAPB")

        # 3. No fallback configured -> stops at primary
        c3 = _make_client(store, "P0000003", "JPIA")
        checked_log.clear()
        avail_map = {"JPIA": {"available": False}, "JAPB": {"available": True}}
        r3 = orch.evaluate_and_book_client(FAKE_ROUTE, c3["id"])
        assert r3["status"] == "NO_SLOTS" and checked_log == ["JPIA"]
        print("[PASS] 3/11 No fallback configured -> stopped strictly at primary")

        # 4. Fallback configured but disabled (or allow_booking=False) -> stops at primary
        c4 = _make_client(store, "P0000004", "JPIA")
        store.add_fallback_center(c4["id"], "JAPB", priority=10, allow_booking=False, enabled=True)
        checked_log.clear()
        r4 = orch.evaluate_and_book_client(FAKE_ROUTE, c4["id"])
        assert r4["status"] == "NO_SLOTS" and checked_log == ["JPIA"]
        print("[PASS] 4/11 Fallback disabled / allow_booking=False -> stopped at primary")

        # 5. Primary returns TIMEOUT -> does NOT interpret as zero slots / no fallback
        c5 = _make_client(store, "P0000005", "JPIA")
        store.add_fallback_center(c5["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        checked_log.clear()
        avail_map = {"JPIA": {"available": False, "error_code": "TIMEOUT"}, "JAPB": {"available": True}}
        r5 = orch.evaluate_and_book_client(FAKE_ROUTE, c5["id"])
        assert r5["error_code"] == "TIMEOUT" and checked_log == ["JPIA"]
        print("[PASS] 5/11 Primary TIMEOUT -> did not misinterpret as 0 slots or trigger fallback")

        # 6. Primary returns CAPTCHA -> pauses for HITL (no fallback)
        c6 = _make_client(store, "P0000006", "JPIA")
        store.add_fallback_center(c6["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        checked_log.clear()
        avail_map = {"JPIA": {"available": False, "error_code": "CAPTCHA_REQUIRED"}, "JAPB": {"available": True}}
        r6 = orch.evaluate_and_book_client(FAKE_ROUTE, c6["id"])
        assert r6["status"] == "ESCALATED_HITL" and checked_log == ["JPIA"]
        print("[PASS] 6/11 Primary CAPTCHA -> paused for HITL")

        # 7. Primary returns 429001 -> activates circuit breaker
        c7 = _make_client(store, "P0000007", "JPIA")
        store.add_fallback_center(c7["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        checked_log.clear()
        avail_map = {"JPIA": {"available": False, "error_code": "ACCOUNT_RESTRICTED_429001"}}
        r7 = orch.evaluate_and_book_client(FAKE_ROUTE, c7["id"])
        assert r7["error_code"] == "ACCOUNT_RESTRICTED_429001" and cb.is_open("vfs-pk-jp") is True
        # Subsequent attempt blocked immediately by circuit breaker
        r7b = orch.evaluate_and_book_client(FAKE_ROUTE, c7["id"])
        assert r7b["error_code"] == "CIRCUIT_OPEN"
        cb.reset("vfs-pk-jp")
        print("[PASS] 7/11 Primary 429001 -> tripped circuit breaker and blocked subsequent call")

        # 8. Multiple clients share primary -> preserves individual fallback authorization
        c8a = _make_client(store, "P0000008", "JPIA")
        c8b = _make_client(store, "P0000009", "JPIA")
        store.add_fallback_center(c8a["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        avail_map = {"JPIA": {"available": False}, "JAPB": {"available": True}}
        assert orch.evaluate_and_book_client(FAKE_ROUTE, c8a["id"])["chosen_location"] == "JAPB"
        assert orch.evaluate_and_book_client(FAKE_ROUTE, c8b["id"])["status"] == "NO_SLOTS"
        print("[PASS] 8/11 Shared primary preserved individual client fallback authorization")

        # 9. Two fallback centers -> respects configured priority order
        c9 = _make_client(store, "P0000010", "JPIA")
        store.add_fallback_center(c9["id"], "LHE", priority=20, allow_booking=True, enabled=True)
        store.add_fallback_center(c9["id"], "JAPB", priority=5, allow_booking=True, enabled=True)
        checked_log.clear()
        avail_map = {"JPIA": {"available": False}, "JAPB": {"available": True}, "LHE": {"available": True}}
        r9 = orch.evaluate_and_book_client(FAKE_ROUTE, c9["id"])
        assert r9["chosen_location"] == "JAPB" and checked_log == ["JPIA", "JAPB"]
        print("[PASS] 9/11 Two fallback centers respected explicit priority order (JAPB before LHE)")

        # 10. Consent revoked -> immediately prevents fallback usage
        c10 = _make_client(store, "P0000011", "JPIA")
        store.add_fallback_center(c10["id"], "JAPB", priority=10, allow_booking=True, enabled=True)
        assert store.revoke_fallback_center(c10["id"], "JAPB") is True
        checked_log.clear()
        r10 = orch.evaluate_and_book_client(FAKE_ROUTE, c10["id"])
        assert r10["status"] == "NO_SLOTS" and checked_log == ["JPIA"]
        print("[PASS] 10/11 Revoked fallback consent immediately blocked fallback")

        # 11. Retried fallback booking submission -> idempotency prevents duplicate submission
        booked_log.clear()
        r11_retry = orch.evaluate_and_book_client(FAKE_ROUTE, c2["id"])
        assert r11_retry["status"] == "SKIPPED" and r11_retry["error_code"] == "ALREADY_LOCKED"
        assert booked_log == []
        assert len(store.list_fallback_audits(c2["id"])) >= 2
        print("[PASS] 11/11 Retried booking prevented duplicate submission + audit trail recorded")

    print("\nALL 11 MULTI-CENTER FALLBACK & BOOKING ORCHESTRATOR TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
