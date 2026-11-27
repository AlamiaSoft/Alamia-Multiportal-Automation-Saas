"""Unit tests for the generic route-driven Runner CLI, CSV/JSON client loader, and OTP webhook poller."""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

from alamia_automation.cli.client_loader import load_clients
from alamia_automation.cli.run_portal import main as cli_main
from alamia_automation.security.webhook_otp_client import build_webhook_otp_fetcher


@dataclass
class FakeHttpRes:
    status_code: int
    body: dict

    def json(self) -> dict:
        return self.body


def run_tests() -> int:
    # 1. Load & validate CSV example
    csv_path = REPO_ROOT / "apps" / "execution-engine" / "examples" / "clients.example.csv"
    clients = load_clients(csv_path)
    assert len(clients) == 2
    assert clients[0]["firstname"] == "ALI" and clients[0]["phone_number"] == "3001234567"
    assert clients[1]["route_code"] == "vfs-pk-nl"
    print("[PASS] CSV client loader validated clients.example.csv")

    # 2. Load & validate JSON + reject missing required fields
    with tempfile.TemporaryDirectory() as td:
        valid_json = Path(td) / "clients.json"
        valid_json.write_text(json.dumps(clients), encoding="utf-8")
        loaded = load_clients(valid_json)
        assert len(loaded) == 2

        bad_json = Path(td) / "bad.json"
        bad_json.write_text(json.dumps([{"firstname": "ONLY"}]), encoding="utf-8")
        try:
            load_clients(bad_json)
            raise AssertionError("Missing required client fields should raise ValueError")
        except ValueError:
            pass
    print("[PASS] JSON client loader validated and rejected incomplete records")

    # 3. Webhook OTP fetcher (both structured otp_code and free-text SMS/email message)
    fetcher_structured = build_webhook_otp_fetcher(
        "https://otp.example.test/api/otp/latest",
        api_token="tok-123",
        timeout_seconds=1,
        poll_interval_seconds=0.05,
        http_get=lambda url, headers, timeout: FakeHttpRes(200, {"otp_code": "558812"}),
    )
    assert fetcher_structured("acct_1") == "558812"

    fetcher_text = build_webhook_otp_fetcher(
        "https://otp.example.test/api/otp/latest",
        timeout_seconds=1,
        poll_interval_seconds=0.05,
        http_get=lambda url, headers, timeout: FakeHttpRes(200, {"message": "Your verification code is 991204"}),
    )
    assert fetcher_text("acct_2") == "991204"
    print("[PASS] Webhook OTP fetcher parsed both structured and free-text OTP responses")

    # 4. Dry-run CLI across all 4 routes (Japan, Netherlands, Austria, GVC Greece)
    cfg_path = REPO_ROOT / "apps" / "execution-engine" / "examples" / "config.example.json"
    for route_dir in ("vfs-japan", "vfs-netherlands", "vfs-austria", "gvc-greece"):
        route_path = REPO_ROOT / "domains" / "visa-appointments" / "routes" / route_dir / "route.json"
        rc = cli_main([
            "--route", str(route_path),
            "--config", str(cfg_path),
            "--clients", str(csv_path),
            "--mode", "execute",
            "--dry-run",
        ])
        assert rc == 0, f"Dry-run failed for {route_dir}"
    print("[PASS] Generic run_portal CLI dry-run succeeded for all 4 routes (Japan, Netherlands, Austria, GVC)")

    print("\nALL RUNNER CLI TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
