"""Tests for Control Plane quota gating, lease settlement, per-account OTP, and N-account isolation."""

from __future__ import annotations

import os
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


def test_quota_bypass_gates_requeue_edit_csv_and_run_precheck() -> None:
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
                        {"route_code": "vfs-pk-de", "enabled": True, "quota_total": 1, "quota_used": 0, "quota_reserved": 0, "remaining": 1},
                        {"route_code": "vfs-pk-nl", "enabled": False, "quota_total": 0, "quota_used": 0, "quota_reserved": 0, "remaining": 0},
                    ],
                },
            )
        return _FakeResp(404, {})

    orig_store = web_server.state.store
    orig_accounts = web_server.state.accounts
    orig_cp = web_server.state.control_plane

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test_bypass_gates.db"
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

            c1 = client.post(
                "/api/clients",
                json={
                    "firstname": "ALI",
                    "surname": "RAZA",
                    "dateofbirth": "1991-01-10",
                    "passportnumber": "BX1000001",
                    "passport_expiry": "2031-01-10",
                    "email": "ali@example.test",
                    "phone_number": "3001111111",
                    "route_code": "vfs-pk-jp",
                    "location_code": "JPIA",
                    "category_code": "SHORT_STAY",
                    "sub_category_code": "Short Stay - Business",
                },
            )
            assert c1.status_code == 200, c1.text
            cid1 = c1.json()["client"]["id"]

            # Pause c1 -> 0 active on vfs-pk-jp -> add c2 on vfs-pk-jp -> allowed
            assert client.patch(f"/api/clients/{cid1}/status", json={"status": "PAUSED"}).status_code == 200
            c2 = client.post(
                "/api/clients",
                json={
                    "firstname": "BILAL",
                    "surname": "KHAN",
                    "dateofbirth": "1992-02-11",
                    "passportnumber": "BX1000002",
                    "passport_expiry": "2032-02-11",
                    "email": "bilal@example.test",
                    "phone_number": "3002222222",
                    "route_code": "vfs-pk-jp",
                    "location_code": "JPIA",
                    "category_code": "SHORT_STAY",
                    "sub_category_code": "Short Stay - Business",
                },
            )
            assert c2.status_code == 200, c2.text
            cid2 = c2.json()["client"]["id"]

            # Re-queueing paused c1 when vfs-pk-jp already has 1 active -> blocked with 402
            rq = client.patch(f"/api/clients/{cid1}/status", json={"status": "QUEUED"})
            assert rq.status_code == 402, rq.text

            # Re-importing paused c1 via CSV resets it to QUEUED -> blocked with 402
            csv_payload = (
                "firstname,surname,dateofbirth,passportnumber,passport_expiry,email,phone_number,"
                "route_code,location_code,category_code,sub_category_code\n"
                "ALI,RAZA,1991-01-10,BX1000001,2031-01-10,ali@example.test,3001111111,"
                "vfs-pk-jp,JPIA,SHORT_STAY,Short Stay - Business\n"
            )
            up_blocked = client.post("/api/clients/upload", files={"file": ("clients.csv", csv_payload, "text/csv")})
            assert up_blocked.status_code == 402, up_blocked.text

            # Re-importing already-QUEUED c2 via CSV does not double-count -> 200
            csv_same = (
                "firstname,surname,dateofbirth,passportnumber,passport_expiry,email,phone_number,"
                "route_code,location_code,category_code,sub_category_code\n"
                "BILAL,KHAN,1992-02-11,BX1000002,2032-02-11,bilal@example.test,3002222222,"
                "vfs-pk-jp,JPIA,SHORT_STAY,Short Stay - Business\n"
            )
            up_ok = client.post("/api/clients/upload", files={"file": ("clients.csv", csv_same, "text/csv")})
            assert up_ok.status_code == 200, up_ok.text

            # Editing c2 route_code to disabled vfs-pk-nl -> 402
            ed_nl = client.put(f"/api/clients/{cid2}", json={"route_code": "vfs-pk-nl"})
            assert ed_nl.status_code == 402, ed_nl.text

            # Add active client on vfs-pk-de, then try editing it to full vfs-pk-jp -> 402
            c3 = client.post(
                "/api/clients",
                json={
                    "firstname": "OMAR",
                    "surname": "SHAH",
                    "dateofbirth": "1993-03-12",
                    "passportnumber": "BX1000003",
                    "passport_expiry": "2033-03-12",
                    "email": "omar@example.test",
                    "phone_number": "3003333333",
                    "route_code": "vfs-pk-de",
                    "location_code": "ISB",
                    "category_code": "STUDENT",
                    "sub_category_code": "Student",
                },
            )
            assert c3.status_code == 200, c3.text
            cid3 = c3.json()["client"]["id"]
            ed_jp = client.put(f"/api/clients/{cid3}", json={"route_code": "vfs-pk-jp"})
            assert ed_jp.status_code == 402, ed_jp.text

            # POST /api/run mode=execute on disabled route -> immediate HTTP 402 precheck
            run_nl = client.post(
                "/api/run",
                json={"mode": "execute", "route_code": "vfs-pk-nl", "center_code": "AMS"},
            )
            assert run_nl.status_code == 402, run_nl.text

            print("[PASS] Re-queue, CSV re-import, route-switch edit, and execute precheck quota gates verified")
        finally:
            web_server.state.store = orig_store
            web_server.state.accounts = orig_accounts
            web_server.state.control_plane = orig_cp


def test_env_credential_token_exchange_cache_and_revocation_guard() -> None:
    token_calls: list[dict[str, Any]] = []
    mode = {"status_mode": "ok"}

    def fake_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        if url.endswith("/api/v1/workers/token"):
            payload = kwargs.get("json") or {}
            token_calls.append(payload)
            if payload.get("password") != "secret-pass":
                return _FakeResp(401, {"ok": False, "error_code": "INVALID_CREDENTIALS", "message": "Bad password"})
            tok = f"alm_wk_issued_{len(token_calls)}"
            return _FakeResp(201, {"ok": True, "token": tok, "worker_id": len(token_calls), "tenant_id": "kamal-express"})

        if url.endswith("/api/v1/license/status"):
            if mode["status_mode"] == "invalid_once":
                mode["status_mode"] = "ok"
                return _FakeResp(401, {"error_code": "INVALID_WORKER_TOKEN", "message": "Worker token is invalid."})
            if mode["status_mode"] == "revoked":
                return _FakeResp(403, {"error_code": "WORKER_REVOKED", "message": "Worker token has been revoked."})
            return _FakeResp(
                200,
                {
                    "tenant_id": "kamal-express",
                    "tenant_name": "KamalExpress",
                    "tenant_active": True,
                    "worker_active": True,
                    "quotas": [{"route_code": "vfs-pk-jp", "enabled": True, "quota_total": 10, "remaining": 10}],
                },
            )
        return _FakeResp(404, {})

    orig_env_tok = os.environ.pop("ALAMIA_WORKER_API_TOKEN", None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "worker_token.json"
            cp1 = ControlPlaneClient(
                base_url="http://127.0.0.1:8000",
                enforcement="strict",
                operator_email="admin@alamia.io",
                operator_password="secret-pass",
                tenant_id="kamal-express",
                worker_name="QA Console",
                token_cache_path=cache_file,
                http_request=fake_http,
            )
            st1 = cp1.get_license_status(force_refresh=True)
            assert st1.get("tenant_id") == "kamal-express", st1
            assert len(token_calls) == 1
            assert cp1.worker_token == "alm_wk_issued_1"
            assert cache_file.exists()

            # Second client instance reuses cached token without re-minting
            cp2 = ControlPlaneClient(
                base_url="http://127.0.0.1:8000",
                enforcement="strict",
                operator_email="admin@alamia.io",
                operator_password="secret-pass",
                tenant_id="kamal-express",
                worker_name="QA Console",
                token_cache_path=cache_file,
                http_request=fake_http,
            )
            st2 = cp2.get_license_status(force_refresh=True)
            assert st2.get("tenant_id") == "kamal-express", st2
            assert len(token_calls) == 1

            # Stale INVALID_WORKER_TOKEN (e.g. local dev DB wiped) auto-refreshes once
            mode["status_mode"] = "invalid_once"
            st3 = cp2.get_license_status(force_refresh=True)
            assert st3.get("tenant_id") == "kamal-express", st3
            assert len(token_calls) == 2
            assert cp2.worker_token == "alm_wk_issued_2"

            # Explicit WORKER_REVOKED (403) MUST fail-closed and NEVER re-mint
            mode["status_mode"] = "revoked"
            st4 = cp2.get_license_status(force_refresh=True)
            assert st4.get("error_code") == "WORKER_REVOKED", st4
            assert len(token_calls) == 2

            # Wrong password surfaces INVALID_CREDENTIALS cleanly
            cp_bad = ControlPlaneClient(
                base_url="http://127.0.0.1:8000",
                enforcement="strict",
                operator_email="admin@alamia.io",
                operator_password="wrong",
                tenant_id="kamal-express",
                token_cache_path=Path(tmp) / "bad_cache.json",
                http_request=fake_http,
            )
            st_bad = cp_bad.get_license_status(force_refresh=True)
            assert st_bad.get("error_code") == "INVALID_CREDENTIALS", st_bad
            print("[PASS] Env credential token exchange, cache reuse, 401 refresh, and 403 revocation guard verified")
    finally:
        if orig_env_tok is not None:
            os.environ["ALAMIA_WORKER_API_TOKEN"] = orig_env_tok


def test_webhook_abort_and_manual_otp_mode_toggle() -> None:
    import threading
    import time

    abort_ev = threading.Event()
    calls = {"n": 0}

    def empty_get(url: str, headers: dict[str, str], timeout: int) -> _FakeResp:
        calls["n"] += 1
        return _FakeResp(200, {"ok": True, "otp_code": None})

    fetcher = build_webhook_otp_fetcher(
        "http://127.0.0.1:8000/api/v1/otp/latest",
        api_token="alm_wk_secret",
        recipient="jp1@gmail.com",
        route_code="vfs-pk-jp",
        timeout_seconds=30,
        poll_interval_seconds=5.0,
        http_get=empty_get,
        abort_event=abort_ev,
    )

    def _interrupt() -> None:
        time.sleep(0.15)
        abort_ev.set()

    t0 = time.monotonic()
    threading.Thread(target=_interrupt, daemon=True).start()
    res = fetcher("acct-1")
    elapsed = time.monotonic() - t0
    assert res is None and elapsed < 2.0, f"Expected immediate interrupt, got {res} in {elapsed:.2f}s"

    # Toggle manual_otp_only via /api/settings/otp-mode and test immediate HITL consumption
    orig_manual = web_server.state.manual_otp_only
    orig_cp = web_server.state.control_plane
    web_server.state.control_plane = ControlPlaneClient(base_url="", enforcement="off")
    try:
        client = TestClient(web_server.app)
        r = client.post("/api/settings/otp-mode", json={"manual_otp_only": True})
        assert r.status_code == 200 and r.json()["manual_otp_only"] is True
        assert client.get("/api/status").json()["manual_otp_only"] is True

        # Pre-populated hitl_otp_value submitted during webhook wait is consumed immediately
        with web_server.state.lock:
            web_server.state.hitl_otp_needed = True
            web_server.state.hitl_otp_value = "654321"
        assert web_server._wait_for_hitl_otp("acct-1") == "654321"
        assert not web_server.state.hitl_otp_needed

        r2 = client.post("/api/settings/otp-mode", json={"manual_otp_only": False})
        assert r2.status_code == 200 and r2.json()["manual_otp_only"] is False
        print("[PASS] Instant webhook abort, Manual OTP Mode toggle, and immediate HITL consumption verified")
    finally:
        web_server.state.manual_otp_only = orig_manual
        web_server.state.control_plane = orig_cp


def test_operator_console_interactive_staff_login_gate_and_logout() -> None:
    lockout_state: dict[str, str | None] = {"error_code": None}

    def fake_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        if url.endswith("/api/v1/workers/token"):
            payload = kwargs.get("json") or {}
            if payload.get("email") == "bilal@kamalexpress.test" and payload.get("password") == "staff-pass-99":
                return _FakeResp(
                    201,
                    {
                        "ok": True,
                        "token": "alm_wk_staff_bilal_1",
                        "worker_id": 7,
                        "worker_name": "Bilal Operator Console",
                        "tenant_id": "kamal-express",
                        "tenant_name": "KamalExpress",
                        "user_id": 12,
                        "user_name": "Bilal Operator",
                        "user_email": "bilal@kamalexpress.test",
                    },
                )
            return _FakeResp(401, {"ok": False, "error_code": "INVALID_CREDENTIALS", "message": "Invalid credentials."})
        if url.endswith("/api/v1/license/status"):
            auth_hdr = (kwargs.get("headers") or {}).get("Authorization", "")
            if auth_hdr != "Bearer alm_wk_staff_bilal_1":
                return _FakeResp(401, {"error_code": "MISSING_WORKER_TOKEN"})
            if lockout_state["error_code"]:
                return _FakeResp(403, {"error_code": lockout_state["error_code"], "message": "Access blocked."})
            return _FakeResp(
                200,
                {
                    "tenant_id": "kamal-express",
                    "tenant_name": "KamalExpress",
                    "tenant_active": True,
                    "worker_id": 7,
                    "worker_name": "Bilal Operator Console",
                    "worker_active": True,
                    "user_id": 12,
                    "user_name": "Bilal Operator",
                    "user_email": "bilal@kamalexpress.test",
                    "quotas": [{"route_code": "vfs-pk-jp", "enabled": True, "quota_total": 10, "quota_used": 0, "quota_reserved": 0, "remaining": 10}],
                },
            )
        return _FakeResp(404, {})

    orig_store = web_server.state.store
    orig_accounts = web_server.state.accounts
    orig_cp = web_server.state.control_plane
    orig_env_tok = os.environ.pop("ALAMIA_WORKER_API_TOKEN", None)
    orig_env_email = os.environ.pop("ALAMIA_OPERATOR_EMAIL", None)
    orig_env_pass = os.environ.pop("ALAMIA_OPERATOR_PASSWORD", None)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test_staff_auth.db"
            cache_file = Path(tmp) / "staff_token.json"
            web_server.state.store = ClientQueueStore(db)
            web_server.state.accounts = AccountPoolStore(db)
            web_server.state.store.create_client({
                "firstname": "SECRET",
                "surname": "APPLICANT",
                "dateofbirth": "1990-01-01",
                "passportnumber": "ZZ9988776",
                "passport_expiry": "2030-01-01",
                "email": "secret@example.test",
                "phone_number": "3000000000",
                "route_code": "vfs-pk-jp",
                "location_code": "JPIA",
                "category_code": "SHORT_STAY",
                "sub_category_code": "Short Stay - Business",
            })
            web_server.state.control_plane = ControlPlaneClient(
                base_url="http://127.0.0.1:8000",
                enforcement="strict",
                token_cache_path=cache_file,
                http_request=fake_http,
            )

            client = TestClient(web_server.app)

            # Before sign-in: PII hidden in /api/status & protected APIs return 401
            st_locked = client.get("/api/status").json()
            assert st_locked["auth"]["auth_required"] is True, st_locked
            assert st_locked["clients"] == [], "Client PII must be redacted before staff sign-in"
            assert client.get("/api/clients").status_code == 401
            assert client.post("/api/run", json={"route_code": "vfs-pk-jp", "mode": "monitor"}).status_code == 401

            # Wrong password rejected with 401
            bad_login = client.post("/api/auth/login", json={"email": "bilal@kamalexpress.test", "password": "wrong"})
            assert bad_login.status_code == 401

            # Valid staff login unlocks console, populates staff name & quota, persists token
            good_login = client.post("/api/auth/login", json={"email": "bilal@kamalexpress.test", "password": "staff-pass-99"})
            assert good_login.status_code == 200, good_login.text
            assert good_login.json()["auth"]["user_name"] == "Bilal Operator"
            assert cache_file.exists()

            st_open = client.get("/api/status").json()
            assert st_open["auth"]["signed_in"] is True
            assert len(st_open["clients"]) == 1
            assert client.get("/api/clients").status_code == 200

            # Logout re-locks console and clears cached token
            out = client.post("/api/auth/logout")
            assert out.status_code == 200
            assert out.json()["auth"]["auth_required"] is True
            assert not cache_file.exists()
            assert client.get("/api/clients").status_code == 401

            # Remote Force Logout, Staff Login Disabled, License Revoked, & License Expired auto-lock cleanly
            for err_code, expected_text in [
                ("SESSION_FORCE_LOGGED_OUT", "Logged out by administrator"),
                ("STAFF_SUSPENDED", "STAFF_SUSPENDED"),
                ("LICENSE_REVOKED", "LICENSE_REVOKED"),
                ("LICENSE_EXPIRED", "LICENSE_EXPIRED"),
            ]:
                lockout_state["error_code"] = None
                relogin = client.post("/api/auth/login", json={"email": "bilal@kamalexpress.test", "password": "staff-pass-99"})
                assert relogin.status_code == 200
                assert cache_file.exists()
                lockout_state["error_code"] = err_code
                web_server.state.control_plane._cached_at = 0.0
                st_revoked = client.get("/api/status").json()
                assert st_revoked["auth"]["auth_required"] is True, st_revoked
                assert expected_text in st_revoked["auth"]["revoked_notice"], st_revoked
                assert st_revoked["clients"] == [], f"PII must be redacted immediately on {err_code}"
                assert not cache_file.exists()
                assert client.get("/api/clients").status_code == 401

            print("[PASS] Operator Console login gate, PII redaction, logout, Force Logout, Staff Disabled, License Revoked & Expired verified")
    finally:
        web_server.state.store = orig_store
        web_server.state.accounts = orig_accounts
        web_server.state.control_plane = orig_cp
        if orig_env_tok is not None:
            os.environ["ALAMIA_WORKER_API_TOKEN"] = orig_env_tok
        if orig_env_email is not None:
            os.environ["ALAMIA_OPERATOR_EMAIL"] = orig_env_email
        if orig_env_pass is not None:
            os.environ["ALAMIA_OPERATOR_PASSWORD"] = orig_env_pass


def test_authorized_payment_card_and_3ds_otp_fetcher() -> None:
    captured_urls: list[str] = []

    def fake_http(method: str, url: str, **kwargs: Any) -> _FakeResp:
        if "/api/v1/payment-cards/authorized" in url:
            assert kwargs.get("params") == {"route_code": "vfs-pk-jp"}
            return _FakeResp(
                200,
                {
                    "ok": True,
                    "card": {
                        "card_last4": "7390",
                        "registered_phone": "+923001111111",
                        "cardholder_name": "Kamal Express",
                        "card_number": "4025123412347390",
                        "expiry_month": "11",
                        "expiry_year": "2028",
                        "cvv": "987",
                    },
                },
            )
        return _FakeResp(404, {"ok": False})

    cp = ControlPlaneClient(
        base_url="http://127.0.0.1:8000",
        worker_token="alm_wk_test",
        http_request=fake_http,
    )
    card = cp.get_authorized_payment_card("vfs-pk-jp")
    assert card is not None
    assert card["card_last4"] == "7390"
    assert card["registered_phone"] == "+923001111111"

    def fake_get(url: str, **kwargs: Any) -> _FakeResp:
        captured_urls.append(url)
        return _FakeResp(200, {"ok": True, "otp_code": "438125"})

    fetcher = build_webhook_otp_fetcher(
        "http://127.0.0.1:8000/api/v1/otp/latest",
        api_token="alm_wk_test",
        recipient=card["registered_phone"],
        route_code="vfs-pk-jp",
        lease_id="lease-3ds-1",
        channel="sms",
        card_last4=card["card_last4"],
        purpose="payment_3ds",
        timeout_seconds=5,
        http_get=fake_get,
    )
    otp = fetcher(card["registered_phone"])
    assert otp == "438125"
    assert len(captured_urls) == 1
    assert "card_last4=7390" in captured_urls[0]
    assert "purpose=payment_3ds" in captured_urls[0]
    assert "lease_id=lease-3ds-1" in captured_urls[0]
    assert "channel=sms" in captured_urls[0]


if __name__ == "__main__":
    test_control_plane_client_fail_closed_and_lease_lifecycle()
    test_operator_console_intake_quota_and_booked_settlement()
    test_n_account_japan_isolation_and_otp_block_quarantine()
    test_webhook_otp_fetcher_passes_recipient_and_route_code()
    test_quota_bypass_gates_requeue_edit_csv_and_run_precheck()
    test_env_credential_token_exchange_cache_and_revocation_guard()
    test_webhook_abort_and_manual_otp_mode_toggle()
    test_operator_console_interactive_staff_login_gate_and_logout()
    test_authorized_payment_card_and_3ds_otp_fetcher()
    print("\nALL CONTROL PLANE & MULTI-ACCOUNT TESTS PASSED (100%).")
