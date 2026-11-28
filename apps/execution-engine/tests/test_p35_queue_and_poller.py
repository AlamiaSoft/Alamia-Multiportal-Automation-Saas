"""Unit & integration tests for P3.5 SQLite Client Queue, AlertDispatcher, and SmartPoller."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

from alamia_automation.alerts.notifier import AlertDispatcher
from alamia_automation.cli.client_loader import load_clients
from alamia_automation.queue.client_store import ClientQueueStore
from alamia_automation.runtime.smart_poller import SmartPoller

FAKE_ROUTES: dict[str, dict[str, Any]] = {
    "vfs-pk-jp": {
        "raw": {"route_code": "vfs-pk-jp", "route_config": {"vac_codes": ["JPIA"], "default_category_code": "JAPC"}},
        "summary": {"route_code": "vfs-pk-jp", "vac_codes": ["JPIA"], "default_category_code": "JAPC"},
    },
    "vfs-pk-nl": {
        "raw": {"route_code": "vfs-pk-nl", "route_config": {"vac_codes": ["NKAR"], "default_category_code": "Default_Netherlands_Pakistan"}},
        "summary": {"route_code": "vfs-pk-nl", "vac_codes": ["NKAR"], "default_category_code": "Default_Netherlands_Pakistan"},
    },
}


def run_tests() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "queue.db"
        store = ClientQueueStore(db_path)

        # 1. Import CSV + verify persistence across store re-open
        csv_path = REPO_ROOT / "apps" / "execution-engine" / "examples" / "clients.example.csv"
        records = load_clients(csv_path)
        summary = store.import_records(records)
        assert summary == {"inserted": 2, "updated": 0, "skipped_locked": 0}, summary

        # Add a second client for the exact same (vfs-pk-jp, JPIA, JAPC) tuple to test deduplication
        dup_target_client = dict(records[0])
        dup_target_client["firstname"] = "BILAL"
        dup_target_client["passportnumber"] = "ZZ9988776"
        dup_target_client["priority"] = 50
        store.import_records([dup_target_client])

        reopened = ClientQueueStore(db_path)
        all_clients = reopened.list_clients()
        assert len(all_clients) == 3
        print("[PASS] SQLite ClientQueueStore persists 3 clients across restarts")

        # 2. Deduplicated poll targets (3 queued clients -> only 2 unique route/center/category targets)
        targets = reopened.get_deduplicated_poll_targets(FAKE_ROUTES)
        assert len(targets) == 2, targets
        jp_target = next(t for t in targets if t["route_code"] == "vfs-pk-jp")
        assert len(jp_target["client_ids"]) == 2
        print("[PASS] Client-driven deduplication collapsed 3 clients into 2 unique poll targets")

        # 3. Atomic booking lock prevents double-booking
        first_id = jp_target["client_ids"][0]
        assert reopened.lock_client_for_booking(first_id) is True
        assert reopened.lock_client_for_booking(first_id) is False
        reopened.update_status(first_id, "QUEUED")
        print("[PASS] Atomic lock_client_for_booking prevents double-booking")

        # 4. SmartPoller: slot found on vfs-pk-jp -> locks top client -> STOPPED_BEFORE_PAYMENT -> AWAITING_PAYMENT + alert
        alerts = AlertDispatcher()
        logs: list[tuple[str, str]] = []
        booked_clients: list[int] = []

        def mock_poll(route_entry: dict[str, Any], service_targets: list[dict[str, Any]], cdp_url: str | None) -> dict[str, Any]:
            rc = route_entry["raw"]["route_code"]
            if rc == "vfs-pk-jp":
                return {
                    "status": "COMPLETED",
                    "data": {"findings": [{"vac_code": "JPIA", "category_code": "JAPC", "available": True, "earliest_date": "2026-12-10"}]},
                }
            # Simulate 401 session expiry on vfs-pk-nl
            return {"status": "FAILED", "error_code": "ACCOUNT_INVALID", "message": "401 Unauthorized"}

        def mock_book(route_entry: dict[str, Any], client: dict[str, Any], cdp_url: str | None) -> dict[str, Any]:
            booked_clients.append(client["id"])
            return {"status": "STOPPED_BEFORE_PAYMENT", "data": {"reference_number": "VFS-JP-2026-001"}}

        poller = SmartPoller(
            store=reopened,
            alerts=alerts,
            routes_provider=lambda: FAKE_ROUTES,
            poll_fn=mock_poll,
            book_fn=mock_book,
            log_fn=lambda lvl, msg: logs.append((lvl, msg)),
        )
        cycle = poller.run_single_cycle()
        assert cycle["targets_checked"] == 2 and cycle["slots_found"] == 1
        assert booked_clients == [first_id]

        updated_client = reopened.get_client(first_id)
        assert updated_client and updated_client["status"] == "AWAITING_PAYMENT"
        assert updated_client["reference_number"] == "VFS-JP-2026-001"
        print("[PASS] SmartPoller matched slot -> locked client -> AWAITING_PAYMENT with Ref#")

        # 5. Re-importing same CSV preserves AWAITING_PAYMENT record (skipped_locked=1)
        reimport = reopened.import_records(records)
        assert reimport["skipped_locked"] == 1
        print("[PASS] Re-importing CSV preserves AWAITING_PAYMENT / BOOKED clients")

        # 6. Verify 401 paused ONLY vfs-pk-nl and emitted SESSION_EXPIRED + AWAITING_PAYMENT alerts
        pst = poller.status()
        assert pst["route_states"]["vfs-pk-nl"]["state"] == "PAUSED_SESSION_EXPIRED"
        assert pst["route_states"]["vfs-pk-jp"]["state"] == "ACTIVE"
        event_types = {a["event_type"] for a in alerts.list_alerts(unacknowledged_only=True)}
        assert {"AWAITING_PAYMENT", "SESSION_EXPIRED", "SLOT_FOUND"}.issubset(event_types), event_types
        assert alerts.acknowledge_all() >= 3
        assert len(alerts.list_alerts(unacknowledged_only=True)) == 0
        print("[PASS] 401 isolated pause + SESSION_EXPIRED / AWAITING_PAYMENT alerts + acknowledge_all verified")

        # 7. Verify opportunistic URN pre-warming stores prewarmed_urn (ARMED) when no slots are open yet
        reopened.set_prewarmed_urn(first_id, "URN-PREWARM-999")
        assert reopened.get_client(first_id)["prewarmed_urn"] == "URN-PREWARM-999"
        print("[PASS] SQLite prewarmed_urn persistence (ARMED state) verified")

    print("\nALL P3.5 QUEUE, ALERT & SMART POLLER TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
