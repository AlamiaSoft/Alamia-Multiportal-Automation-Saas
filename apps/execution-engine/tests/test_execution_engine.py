"""End-to-end proof tests for Alamia Execution Engine, Consented Email OTP,
Shared VFSAdapter (Japan + Austria), and GVCAdapter concurrent coexistence.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "execution-engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "sdk-python" / "src"))
sys.path.insert(0, str(REPO_ROOT / "domains" / "visa-appointments"))

from alamia_contracts import validate_contract
from alamia_automation.capabilities.models import UnknownAdapterError
from alamia_automation.context.portal_context import AccountMaterial, PortalContext
from alamia_automation.registry.adapter_registry import AdapterRegistry
from alamia_automation.runtime.executor import TaskExecutor
from alamia_automation.security.otp_provider import (
    AuthorizedEmailOtpProvider,
    CompositeOtpResolver,
    ManualHitlOtpProvider,
)
from adapters.register import register_visa_domain_adapters


@dataclass
class FakeResponse:
    status_code: int
    payload: dict[str, Any]

    def json(self) -> dict[str, Any]:
        return self.payload


class FakeHttpClient:
    """Deterministic HTTP mock capturing headers & payloads per portal."""

    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, json: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: int = 30) -> FakeResponse:
        self.calls.append({"method": "POST", "url": url, "json": json or {}, "headers": headers or {}})
        return self._handler("POST", url, json or {}, headers or {})

    def put(self, url: str, json: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: int = 15) -> FakeResponse:
        self.calls.append({"method": "PUT", "url": url, "json": json or {}, "headers": headers or {}})
        return self._handler("PUT", url, json or {}, headers or {})


class FakeImapClient:
    """In-memory IMAP4_SSL stub delivering a synthetic VFS OTP email."""

    def __init__(self, raw_email: bytes) -> None:
        self.raw_email = raw_email
        self.logged_in = False

    def login(self, user: str, pwd: str):
        self.logged_in = True
        return "OK", [b"Logged in"]

    def select(self, mailbox: str = "INBOX"):
        return "OK", [b"1"]

    def search(self, charset, criterion: str):
        return "OK", [b"1"]

    def fetch(self, msg_id: bytes, parts: str):
        return "OK", [(b"1 (RFC822)", self.raw_email)]

    def logout(self):
        return "BYE", []


def load_route(route_dir: str) -> dict[str, Any]:
    path = REPO_ROOT / "domains" / "visa-appointments" / "routes" / route_dir / "route.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_contract("PortalContext", data)
    return data


def build_vfs_handler(route_token: str, *, slot_status: int = 200):
    def handler(method: str, url: str, body: dict[str, Any], headers: dict[str, str]) -> FakeResponse:
        if url.endswith("/user/login"):
            return FakeResponse(200, {"accessToken": route_token})
        assert headers.get("authorize") == route_token, f"Cross-route token leak! Expected {route_token}, got {headers.get('authorize')}"
        if url.endswith("/appointment/CheckIsSlotAvailable"):
            if slot_status == 409:
                return FakeResponse(409, {"error": {"description": "No slots"}})
            return FakeResponse(200, {"earliestDate": "2026-12-10", "earliestSlotLists": [{"id": "slot_1"}]})
        if url.endswith("/appointment/applicants"):
            return FakeResponse(200, {"urn": f"URN-{route_token}", "status": "OK"})
        if url.endswith("/appointment/fees"):
            return FakeResponse(200, {"feeDetails": [{"amount": 100}]})
        if url.endswith("/appointment/applicantotp"):
            return FakeResponse(200, {"isOTPGenerated": True, "isOTPValidated": bool(body.get("OTP"))})
        if url.endswith("/appointment/calendar"):
            return FakeResponse(200, {"calendars": [{"date": "2026-12-10"}]})
        if url.endswith("/appointment/timeslot"):
            return FakeResponse(200, {"slots": [{"allocationId": "ALLOC-99"}]})
        if url.endswith("/appointment/schedule"):
            return FakeResponse(200, {"RequestRefNo": "VFS-JPN-2026-991", "IsPaymentRequired": True, "IsAppointmentBooked": False})
        return FakeResponse(404, {})
    return handler


def build_gvc_handler(token: str):
    def handler(method: str, url: str, body: dict[str, Any], headers: dict[str, str]) -> FakeResponse:
        if url.endswith("/api/v1/auth/login"):
            return FakeResponse(200, {"token": token})
        assert headers.get("Authorization") == f"Bearer {token}"
        if url.endswith("/api/v1/periodslot/slots"):
            return FakeResponse(200, {"code": "SUCCESS", "returnobject": {"slots": [{"id": 1, "isavailable": True, "isselectable": True}]}})
        return FakeResponse(404, {})
    return handler


def run_tests() -> int:
    # 1. Validate all 4 domain route configs against canonical PortalContext JSON Schema
    jpn_ctx = PortalContext.from_dict(load_route("vfs-japan"))
    aut_ctx = PortalContext.from_dict(load_route("vfs-austria"))
    nld_ctx = PortalContext.from_dict(load_route("vfs-netherlands"))
    gvc_ctx = PortalContext.from_dict(load_route("gvc-greece"))
    print("[PASS] All 4 route.json files validated against canonical PortalContext schema")

    # 2. Registry registration & unknown-provider rejection
    registry = AdapterRegistry()
    register_visa_domain_adapters(registry)
    assert registry.list_registered() == ["gvc", "vfs"]
    try:
        registry.create(PortalContext(
            domain_id="other", provider_code="unknown", adapter_key="unknown_portal",
            route_code="unknown-r1", base_url="https://unknown.example.test", config_version=1
        ))
        raise AssertionError("Unknown adapter should have raised UnknownAdapterError")
    except UnknownAdapterError:
        print("[PASS] AdapterRegistry rejects unknown adapter_key cleanly")

    # 3. Consented Email-OTP Auto-Retrieval -> VFS Japan Execution -> Clean Payment Stop
    raw_otp_email = (
        b"From: VFS Global <noreply@vfsglobal.com>\r\n"
        b"Subject: Your VFS Verification Code\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Hello, your one-time password (OTP) is 739104. Valid for 5 minutes."
    )
    email_otp_provider = AuthorizedEmailOtpProvider(
        imap_factory=lambda host, port: FakeImapClient(raw_otp_email),
        poll_interval_seconds=0.05,
    )
    resolver = CompositeOtpResolver([email_otp_provider, ManualHitlOtpProvider(lambda _: "000000")])
    executor = TaskExecutor(registry=registry, otp_resolver=resolver)

    jpn_http = FakeHttpClient(build_vfs_handler("TOK-JPN"))
    consented_account = AccountMaterial(
        account_id="acct_jpn_1",
        username="agency_jpn@example.test",
        password="synthetic-password",
        otp_auto_retrieval_consented=True,
        email_imap_host="imap.example.test",
        email_username="agency_jpn@example.test",
        email_password="synthetic-app-password",
    )
    res_exec = executor.run(
        jpn_ctx,
        consented_account,
        {
            "operation": "execute",
            "service_targets": [{"service_code": "JPIA:JAPC", "location_code": "JPIA", "category_code": "JAPC", "date_from": "2026-12-10"}],
            "stop_before_payment": True,
        },
        adapter_kwargs={"http_client": jpn_http},
    )
    assert res_exec.status == "STOPPED_BEFORE_PAYMENT", f"Expected STOPPED_BEFORE_PAYMENT, got {res_exec}"
    assert res_exec.data["reference_number"] == "VFS-JPN-2026-991"
    otp_calls = [c for c in jpn_http.calls if c["url"].endswith("/appointment/applicantotp")]
    assert len(otp_calls) == 2 and otp_calls[1]["json"]["OTP"] == "739104"
    print("[PASS] Consented Email-OTP auto-retrieved '739104', submitted to VFS Japan, and stopped cleanly before payment")

    # 4. Unconsented account MUST NOT read email inbox (falls back cleanly to HITL)
    unconsented_account = AccountMaterial(
        account_id="acct_jpn_2",
        username="no_consent@example.test",
        password="synthetic-password",
        otp_auto_retrieval_consented=False,
        email_imap_host="imap.example.test",
        email_username="no_consent@example.test",
        email_password="synthetic-app-password",
    )
    hitl_only_resolver = CompositeOtpResolver([
        AuthorizedEmailOtpProvider(imap_factory=lambda h, p: (_ for _ in ()).throw(AssertionError("IMAP must not be called without consent!"))),
        ManualHitlOtpProvider(prompt_callback=None),
    ])
    res_no_consent = TaskExecutor(registry=registry, otp_resolver=hitl_only_resolver).run(
        jpn_ctx,
        unconsented_account,
        {"operation": "execute", "service_targets": [{"service_code": "JPIA:JAPC"}]},
        adapter_kwargs={"http_client": FakeHttpClient(build_vfs_handler("TOK-NOCONSENT"))},
    )
    assert res_no_consent.status == "ESCALATED_HITL" and res_no_consent.error_code == "HITL_REQUIRED"
    print("[PASS] Unconsented account blocked from IMAP access and escalated cleanly to HITL")

    # 5. VFS Austria pre-OTP CAPTCHA hook enforced by route config
    aut_exec = executor.run(
        aut_ctx,
        consented_account,
        {"operation": "execute", "service_targets": [{"service_code": "AVACISB:Default_Austria_Pakistan"}]},
        adapter_kwargs={"http_client": FakeHttpClient(build_vfs_handler("TOK-AUT"))},
    )
    assert aut_exec.status == "FAILED" and aut_exec.error_code == "CAPTCHA_REQUIRED"
    print("[PASS] VFS Austria route config enforced pre-OTP CAPTCHA requirement cleanly")

    # 5b. VFS Netherlands skips OTP cleanly (otp_policy.enabled=False) and reaches payment stop
    nld_http = FakeHttpClient(build_vfs_handler("TOK-NLD"))
    nld_exec = executor.run(
        nld_ctx,
        AccountMaterial("acct_nld_1", "nld@example.test", "pwd"),
        {"operation": "execute", "service_targets": [{"service_code": "NKAR:Default_Netherlands_Pakistan", "location_code": "NKAR", "category_code": "Default_Netherlands_Pakistan", "date_from": "2026-12-10"}], "stop_before_payment": True},
        adapter_kwargs={"http_client": nld_http},
    )
    assert nld_exec.status == "STOPPED_BEFORE_PAYMENT"
    assert not any(c["url"].endswith("/appointment/applicantotp") for c in nld_http.calls)
    print("[PASS] VFS Netherlands route skipped OTP cleanly and stopped before payment")

    # 6. Concurrent GVC Greece + VFS Japan + VFS Austria monitoring coexistence
    def run_gvc():
        return executor.run(
            gvc_ctx,
            AccountMaterial("acct_gvc", "gvc@example.test", "pwd"),
            {
                "operation": "monitor",
                "service_targets": [
                    {"service_code": "138:26", "location_code": "138", "category_code": "26", "date_from": "2026-12-01"},  # Tue -> Active
                    {"service_code": "138:26", "location_code": "138", "category_code": "26", "date_from": "2026-12-05"},  # Sat -> Skipped
                    {"service_code": "138:0", "location_code": "138", "category_code": "0", "date_from": "2026-12-01"},    # Type 0 -> Skipped
                ],
            },
            adapter_kwargs={"http_client": FakeHttpClient(build_gvc_handler("TOK-GVC"))},
        )

    def run_vfs_jpn():
        return executor.run(
            jpn_ctx,
            AccountMaterial("acct_jpn", "jpn@example.test", "pwd"),
            {"operation": "monitor", "service_targets": [{"service_code": "JPIA:JAPC", "location_code": "JPIA", "category_code": "JAPC"}]},
            adapter_kwargs={"http_client": FakeHttpClient(build_vfs_handler("TOK-JPN-CONC", slot_status=200))},
        )

    def run_vfs_aut():
        return executor.run(
            aut_ctx,
            AccountMaterial("acct_aut", "aut@example.test", "pwd"),
            {"operation": "monitor", "service_targets": [{"service_code": "AVACISB:Default_Austria_Pakistan", "location_code": "AVACISB", "category_code": "Default_Austria_Pakistan"}]},
            adapter_kwargs={"http_client": FakeHttpClient(build_vfs_handler("TOK-AUT-CONC", slot_status=409))},
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_gvc = pool.submit(run_gvc)
        f_jpn = pool.submit(run_vfs_jpn)
        f_aut = pool.submit(run_vfs_aut)
        r_gvc, r_jpn, r_aut = f_gvc.result(), f_jpn.result(), f_aut.result()

    assert r_gvc.status == "COMPLETED" and len(r_gvc.data["findings"]) == 1 and len(r_gvc.data["skipped"]) == 2
    assert r_jpn.status == "COMPLETED" and r_jpn.data["findings"][0]["available"] is True
    assert r_aut.status == "COMPLETED" and r_aut.data["findings"][0]["available"] is False and r_aut.data["findings"][0]["status_code"] == 409
    print("[PASS] Concurrent GVC Greece + VFS Japan + VFS Austria coexistence passed with zero cross-provider leakage")

    print("\nALL EXECUTION ENGINE & COEXISTENCE PROOF TESTS PASSED (100%).")
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
