"""Tests for Control Plane quota gating, lease settlement, per-account OTP, and N-account isolation."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
for p in (
    REPO_ROOT / "apps" / "execution-engine" / "src",
    REPO_ROOT / "packages" / "sdk-python" / "src",
    REPO_ROOT / "domains" / "visa-appointments",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from alamia_automation.queue.account_store import AccountPoolStore
from alamia_automation.queue.client_store import ClientQueueStore
from alamia_automation.security.control_plane_client import ControlPlaneClient
from alamia_automation.security.webhook_otp_client import build_webhook_otp_fetcher
from alamia_automation.web import server as web_server


class _FakeResp:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict[str, Any]:
        return self._payload


def test_control_plane_client_fail_closed_and_lease_lifecycle() -> None:
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def fake_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        calls.append((method, url, kwargs.get("json")))
        if url.endswith("/api/v1/license/status"):
            return _FakeResp(
                200,
                {
                    "tenant_id": "kamal-express",
                    "tenant_name": "KamalExpress",
                    "tenant_active": True,
                    "worker_active": True,
                    "quotas": [
                        {"route_code": "vfs-pk-jp", "enabled": True, "quota_total": 2, "quota_used": 0, "quota_reserved": 0, "remaining": 2},
                    ],
                },
            )
        if url.endswith("/api/v1/bookings/authorize"):
            if (kwargs.get("json") or {}).get("route_code") == "vfs-pk-jp":
                return _FakeResp(201, {"ok": True, "lease_id": "lease-uuid-1", "remaining_quota": 1})
            return _FakeResp(402, {"ok": False, "error_code": "QUOTA_EXCEEDED", "message": "No quota", "remaining_quota": 0})
        if "/report" in url:
            st = (kwargs.get("json") or {}).get("status")
            return _FakeResp(200, {"ok": True, "lease_id": "lease-uuid-1", "status": st, "remaining_quota": 1})
        return _FakeResp(404, {})

    cp = ControlPlaneClient(
        base_url="http://127.0.0.1:8000",
        worker_token="alm_wk_test",
        enforcement="strict",
        http_request=fake_http,
    )
    assert cp.is_configured()
    assert cp.playbook_url("vfs-pk-jp") == "http://127.0.0.1:8000/playbooks/vfs-pk-jp"

    # Intake check: 1 active + 1 adding <= 2 remaining -> allowed
    ok, msg, _ = cp.check_intake_quota("vfs-pk-jp", active_client_count=1, adding_count=1)
    assert ok and msg == ""

    # Intake check: 2 active + 1 adding > 2 remaining -> blocked!
    ok2, msg2, _ = cp.check_intake_quota("vfs-pk-jp", active_client_count=2, adding_count=1)
    assert not ok2 and "Quota exceeded" in msg2

    # Unlicensed country blocked!
    ok3, msg3, _ = cp.check_intake_quota("vfs-pk-nl", active_client_count=0, adding_count=1)
    assert not ok3 and "not enabled" in msg3

    # Authorize & report lifecycle
    auth = cp.authorize_booking(route_code="vfs-pk-jp", center_code="JPIA")
    assert auth["ok"] and auth["lease_id"] == "lease-uuid-1"
    rep = cp.report_booking("lease-uuid-1", "BOOKED", portal_ref_no="1051202265")
    assert rep["ok"] and rep["status"] == "BOOKED"

    # Fail-closed when Control Plane is unreachable
    def broken_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        raise ConnectionError("Control Plane offline")

    cp_down = ControlPlaneClient(
        base_url="http://127.0.0.1:8000",
        worker_token="alm_wk_test",
        enforcement="strict",
        http_request=broken_http,
    )
    denied = cp_down.authorize_booking(route_code="vfs-pk-jp")
    assert not denied["ok"] and denied["error_code"] == "CONTROL_PLANE_UNREACHABLE"
    print("[PASS] ControlPlaneClient fail-closed quota, intake check, and lease settlement verified")


def test_operator_console_intake_quota_and_booked_settlement() -> None:
    reported: list[tuple[str, str, str]] = []

    def fake_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        if url.endswith("/api/v1/license/status"):
            return _FakeResp(
                200,
                {
                    "tenant_id": "kamal-express",
                    "tenant_name": "KamalExpress",
                    "tenant_active": True,
                    "worker_active": True,
                    "quotas": [
                        {"route_code": "vfs-pk-jp", "enabled": True, "quota_total": 1, "quota_used": 0, "quota_reserved": 0, "remaining": 1},
                    ],
                },
            )
        if "/report" in url:
            body = kwargs.get("json") or {}
            reported.append((url, str(body.get("status")), str(body.get("portal_ref_no") or "")))
            return _FakeResp(200, {"ok": True, "remaining_quota": 0})
        return _FakeResp(404, {})

    orig_store = web_server.state.store
    orig_accounts = web_server.state.accounts
    orig_cp = web_server.state.control_plane

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test_quota.db"
        web_server.state.store = ClientQueueStore(db)
        web_server.state.accounts = AccountPoolStore(db)
        web_server.state.control_plane = ControlPlaneClient(
            base_url="http://127.0.0.1:8000",
            worker_token="alm_wk_test",
            enforcement="strict",
            http_request=fake_http,
        )
        try:
            client = TestClient(web_server.app)

            # Client #1 on vfs-pk-jp succeeds (quota = 1)
            r1 = client.post(
                "/api/clients",
                json={
                    "firstname": "HAMZA",
                    "surname": "TARIQ",
                    "dateofbirth": "1992-05-14",
                    "passportnumber": "AX3104821",
                    "passport_expiry": "2032-05-14",
                    "email": "hamza@example.test",
                    "phone_number": "3001234567",
                    "route_code": "vfs-pk-jp",
                    "location_code": "JPIA",
                    "category_code": "SHORT_STAY",
                    "sub_category_code": "Short Stay - Business",
                },
            )
            assert r1.status_code == 200, r1.text
            cid = r1.json()["client"]["id"]

            # Client #2 on vfs-pk-jp blocked with HTTP 402 (quota = 1, already 1 active!)
            r2 = client.post(
                "/api/clients",
                json={
                    "firstname": "USMAN",
                    "surname": "FAROOQ",
                    "dateofbirth": "1994-03-10",
                    "passportnumber": "AX3104822",
                    "passport_expiry": "2033-03-10",
                    "email": "usman@example.test",
                    "phone_number": "3007654321",
                    "route_code": "vfs-pk-jp",
                    "location_code": "JPIA",
                    "category_code": "JAPD",
                    "sub_category_code": "Long Term Stay with Certificate of Eligibility",
                },
            )
            assert r2.status_code == 402, r2.text

            # Attach lease_id and mark BOOKED -> triggers Control Plane BOOKED settlement
            web_server.state.store.set_lease_id(cid, "lease-abc-123")
            r3 = client.patch(f"/api/clients/{cid}/status", json={"status": "BOOKED", "reference_number": "1051202265"})
            assert r3.status_code == 200
            assert len(reported) == 1
            assert reported[0][1] == "BOOKED"
            assert reported[0][2] == "1051202265"

            # Verify /api/clients/template?route_code=vfs-pk-jp serves exact Japan codes
            tpl = client.get("/api/clients/template?route_code=vfs-pk-jp")
            assert tpl.status_code == 200
            assert "vfs-pk-jp,JPIA,SHORT_STAY,Short Stay - Business" in tpl.text
            print("[PASS] Operator Console intake quota gate (402), BOOKED settlement, and Japan CSV template verified")
        finally:
            web_server.state.store = orig_store
            web_server.state.accounts = orig_accounts
            web_server.state.control_plane = orig_cp


def test_n_account_japan_isolation_and_otp_block_quarantine() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        pool = AccountPoolStore(Path(tmp) / "accounts.db")
        a1 = pool.create_account(label="JP Booker 1", route_code="vfs-pk-jp", role="booker", username="jp1@gmail.com", password="pw1")
        a2 = pool.create_account(label="JP Booker 2", route_code="vfs-pk-jp", role="booker", username="jp2@gmail.com", password="pw2")
        a3 = pool.create_account(label="JP Monitor 1", route_code="vfs-pk-jp", role="monitor", username="jp-mon@gmail.com", password="pw3")

        # Distinct session keys & distinct isolated CDP ports for each account
        keys = {web_server._session_cache_key("vfs-pk-jp", a["id"]) for a in (a1, a2, a3)}
        ports = {web_server._cdp_port_for_account(a["id"]) for a in (a1, a2, a3)}
        assert len(keys) == 3, f"Expected 3 unique session keys, got {keys}"
        assert len(ports) == 3, f"Expected 3 unique isolated CDP ports, got {ports}"

        # Quarantine Booker 1 on 2.5h VFS OTP block -> pick_account rotates cleanly to Booker 2
        pool.quarantine_account(a1["id"], hours=2.5, reason="VFS 2h OTP limit", status="COOLDOWN_OTP_BLOCK")
        picked = pool.pick_account("vfs-pk-jp", role="booker")
        assert picked is not None and picked["id"] == a2["id"]
        print("[PASS] N-account Japan session/CDP isolation and COOLDOWN_OTP_BLOCK failover verified")


def test_webhook_otp_fetcher_passes_recipient_and_route_code() -> None:
    seen_urls: list[str] = []

    def fake_get(url: str, headers: dict[str, str], timeout: int) -> _FakeResp:
        seen_urls.append(url)
        assert headers.get("Authorization") == "Bearer alm_wk_secret"
        return _FakeResp(200, {"ok": True, "otp_code": "375197"})

    fetcher = build_webhook_otp_fetcher(
        "http://127.0.0.1:8000/api/v1/otp/latest",
        api_token="alm_wk_secret",
        recipient="jp1@gmail.com",
        route_code="vfs-pk-jp",
        lease_id="lease-99",
        since_iso="2026-12-01T14:00:00+00:00",
        timeout_seconds=5,
        http_get=fake_get,
    )
    code = fetcher("pool-1-JP-Booker-1")
    assert code == "375197"
    assert len(seen_urls) == 1
    assert "recipient=jp1%40gmail.com" in seen_urls[0]
    assert "route_code=vfs-pk-jp" in seen_urls[0]
    assert "lease_id=lease-99" in seen_urls[0]
    print("[PASS] Webhook OTP fetcher passes recipient, route_code, lease_id, and since cleanly")


if __name__ == "__main__":
    test_control_plane_client_fail_closed_and_lease_lifecycle()
    test_operator_console_intake_quota_and_booked_settlement()
    test_n_account_japan_isolation_and_otp_block_quarantine()
    test_webhook_otp_fetcher_passes_recipient_and_route_code()
    print("\nALL CONTROL PLANE & MULTI-ACCOUNT TESTS PASSED (100%).")
