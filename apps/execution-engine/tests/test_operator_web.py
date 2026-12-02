"""Tests for the staff-facing Alamia Operator Console web API (P3.5 SQLite queue + poller + alerts)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

# Isolate test SQLite DB and offline Control Plane mode so tests never touch operator's real queue
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["ALAMIA_QUEUE_DB_PATH"] = str(Path(_TMP_DIR.name) / "test_operator_queue.db")
os.environ["ALAMIA_QUOTA_ENFORCEMENT"] = "off"

from alamia_automation.web.server import app


def run_tests() -> int:
    client = TestClient(app)

    # 1. Serves HTML UI cleanly
    res_home = client.get("/")
    assert res_home.status_code == 200 and "ALAMIA OPERATOR CONSOLE" in res_home.text
    print("[PASS] GET / serves Operator Console HTML UI")

    # 2. Dynamically discovers all 4 configured routes
    res_routes = client.get("/api/routes")
    assert res_routes.status_code == 200
    codes = {r["route_code"] for r in res_routes.json()["routes"]}
    assert {"vfs-pk-jp", "vfs-pk-nl", "vfs-pk-at", "gvc-pk-gr"}.issubset(codes)
    print(f"[PASS] GET /api/routes discovered: {sorted(codes)}")

    # 3. Serves downloadable sample CSV template
    res_tpl = client.get("/api/clients/template")
    assert res_tpl.status_code == 200 and "passportnumber" in res_tpl.text and "vfs-pk-nl" in res_tpl.text
    print("[PASS] GET /api/clients/template serves sample CSV")

    # 4. Uploads and persists CSV client roster into SQLite
    csv_path = REPO_ROOT / "apps" / "execution-engine" / "examples" / "clients.example.csv"
    with csv_path.open("rb") as fh:
        res_upload = client.post("/api/clients/upload", files={"file": ("clients.csv", fh, "text/csv")})
    assert res_upload.status_code == 200 and res_upload.json()["count"] == 2
    first_id = res_upload.json()["clients"][0]["id"]
    print("[PASS] POST /api/clients/upload persisted CSV roster (2 clients) into SQLite")

    # 5. Status update + alert test + ack-all + poller status
    res_patch = client.patch(f"/api/clients/{first_id}/status", json={"status": "BOOKED", "reference_number": "REF-99"})
    assert res_patch.status_code == 200 and res_patch.json()["client"]["status"] == "BOOKED"

    res_alert = client.post("/api/alerts/test")
    assert res_alert.status_code == 200
    res_status = client.get("/api/status")
    st = res_status.json()
    assert res_status.status_code == 200 and st["clients_count"] == 2
    assert st["unacknowledged_alerts_count"] == 1
    assert len(st["poller"]["active_poll_targets"]) == 1  # only 1 client remains QUEUED
    client.post("/api/alerts/ack-all")
    assert client.get("/api/status").json()["unacknowledged_alerts_count"] == 0
    print("[PASS] PATCH client status, alert emit/ack, and deduplicated poller target count verified")

    _TMP_DIR.cleanup()
    print("\nALL OPERATOR CONSOLE WEB TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
