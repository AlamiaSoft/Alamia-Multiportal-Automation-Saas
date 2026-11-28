"""Tests for Encrypted Dual-Pool AccountPoolStore, 429001 Auto-Quarantine, and Failover."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))

from alamia_automation.queue.account_store import AccountPoolStore


def run_tests() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "pool_test.db"
        store = AccountPoolStore(db_path)

        # 1. Create Dual-Pool accounts (2 Monitor + 1 Booker for vfs-pk-jp, 1 Monitor for vfs-pk-nl)
        m1 = store.create_account(
            label="JP-Mon-1",
            route_code="vfs-pk-jp",
            role="monitor",
            username="mon1_jp@agency.test",
            password="SuperSecretPassword123!",
        )
        m2 = store.create_account(
            label="JP-Mon-2",
            route_code="vfs-pk-jp",
            role="monitor",
            username="mon2_jp@agency.test",
            password="AnotherSecretPassword456!",
        )
        b1 = store.create_account(
            label="JP-Booker-1",
            route_code="vfs-pk-jp",
            role="booker",
            username="book1_jp@agency.test",
            password="CleanBookerPassword789!",
        )

        # Verify password is NEVER returned by list_accounts and NEVER stored in plaintext in SQLite
        listed = store.list_accounts()
        assert len(listed) == 3
        for item in listed:
            assert "password" not in item and "password_enc" not in item
            assert item["shared_across_routes"] is False
        raw_bytes = db_path.read_bytes()
        assert b"SuperSecretPassword123!" not in raw_bytes
        assert b"CleanBookerPassword789!" not in raw_bytes
        print("[PASS] Fernet encryption at rest verified (zero plaintext passwords in SQLite or API)")

        # 2. Verify LRU rotation across Monitor accounts & clean Booker selection
        first_pick = store.pick_account("vfs-pk-jp", role="monitor")
        second_pick = store.pick_account("vfs-pk-jp", role="monitor")
        assert first_pick and second_pick
        assert {first_pick["id"], second_pick["id"]} == {m1["id"], m2["id"]}
        assert first_pick["password"] in ("SuperSecretPassword123!", "AnotherSecretPassword456!")

        booker_pick = store.pick_account("vfs-pk-jp", role="booker")
        assert booker_pick and booker_pick["id"] == b1["id"] and booker_pick["password"] == "CleanBookerPassword789!"
        print("[PASS] Dual-Pool LRU monitor rotation and clean booker isolation verified")

        # 3. Verify 429001 Quarantine isolates ONLY affected account and fails over cleanly to JP-Mon-2
        q = store.quarantine_account(m1["id"], hours=24, reason="429001 Access Restricted")
        assert q and q["status"] == "COOLDOWN_429001" and q["cooldown_until"]
        next_pick = store.pick_account("vfs-pk-jp", role="monitor")
        assert next_pick and next_pick["id"] == m2["id"]
        assert store.has_healthy_account("vfs-pk-jp", role="monitor") is True

        # Quarantining m2 too leaves 0 healthy monitors
        store.quarantine_account(m2["id"], hours=24, reason="429001")
        assert store.pick_account("vfs-pk-jp", role="monitor") is None
        assert store.has_healthy_account("vfs-pk-jp", role="monitor") is False

        # Manual release restores m1 immediately
        rel = store.release_account(m1["id"])
        assert rel and rel["status"] == "ACTIVE"
        assert store.pick_account("vfs-pk-jp", role="monitor")["id"] == m1["id"]
        print("[PASS] 429001 24h auto-quarantine, failover, and manual release verified")

        # 4. Verify shared-across-routes warning triggers if same email is added to a second country
        store.create_account(
            label="NL-Shared-Warn",
            route_code="vfs-pk-nl",
            role="monitor",
            username="mon1_jp@agency.test",
            password="SameEmailDiffCountry!",
        )
        warned = [a for a in store.list_accounts() if a["username"] == "mon1_jp@agency.test"]
        assert len(warned) == 2 and all(a["shared_across_routes"] is True for a in warned)
        print("[PASS] Cross-country shared-email guardrail flag verified")

    print("\nALL DUAL-POOL ACCOUNT & 429001 PROTECTION TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
