"""Tests for the staff-facing Alamia Operator Console web API."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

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

    # 3. Uploads and validates CSV client roster
    csv_path = REPO_ROOT / "apps" / "execution-engine" / "examples" / "clients.example.csv"
    with csv_path.open("rb") as fh:
        res_upload = client.post("/api/clients/upload", files={"file": ("clients.csv", fh, "text/csv")})
    assert res_upload.status_code == 200 and res_upload.json()["count"] == 2
    print("[PASS] POST /api/clients/upload validated CSV roster (2 clients)")

    # 4. Status endpoint reflects uploaded clients cleanly
    res_status = client.get("/api/status")
    assert res_status.status_code == 200 and res_status.json()["clients_count"] == 2
    print("[PASS] GET /api/status reports live state cleanly")

    print("\nALL OPERATOR CONSOLE WEB TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
