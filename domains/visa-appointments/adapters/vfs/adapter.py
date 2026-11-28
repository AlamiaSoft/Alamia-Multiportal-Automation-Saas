"""Shared VFS Global Lift API Adapter (route-config driven for Japan, Austria, etc.).

Built directly from verified Discovery Studio captures on https://lift-api.vfsglobal.com.
Supports:
- Dynamic route configuration (mission_code, country_code, vac_codes, otp.requires_pre_otp_captcha)
- Consented email-OTP retrieval + HITL fallback via CompositeOtpResolver
- Evidence-backed confirmation & mandatory Payment Checkpoint stop
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from alamia_automation.adapters.base import AutomationAdapter
from alamia_automation.capabilities.models import (
    AdapterError,
    OperationResult,
    PaymentCheckpointStopError,
    PortalCapabilities,
)
from alamia_automation.context.portal_context import AccountMaterial, PortalContext


class VFSAdapter(AutomationAdapter):
    adapter_key = "vfs"

    def __init__(
        self,
        context: PortalContext,
        otp_resolver: Any | None = None,
        http_client: Any | None = None,
        pre_auth_token: str | None = None,
        pre_auth_cookies: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(context=context, otp_resolver=otp_resolver)
        self._http = http_client
        self._authorize_token: str | None = pre_auth_token
        self._pre_auth_cookies = pre_auth_cookies or []

    def capabilities(self) -> PortalCapabilities:
        supported = frozenset(self.context.route_config.get("supported_operations") or [
            "availability_monitoring",
            "search_discovery",
            "form_preparation",
            "form_submission",
            "otp_assisted_verification",
            "confirmation_verification",
        ])
        return PortalCapabilities(
            supported_operations=supported,
            unsupported_operations=frozenset(["cancellation"]),
            supports_otp_auto_retrieval=self.context.otp_policy.enabled,
            requires_human_payment_stop=True,
        )

    def initialize(self, account: AccountMaterial) -> None:
        super().initialize(account)
        if self._http is None:
            try:
                from curl_cffi import requests as c_requests
                self._http = c_requests.Session(impersonate="chrome120")
            except ImportError:
                import requests
                self._http = requests.Session()
            if account.proxy_string:
                self._http.proxies = {
                    "http": account.proxy_string,
                    "https": account.proxy_string,
                }
        if self._pre_auth_cookies and hasattr(self._http, "cookies"):
            for c in self._pre_auth_cookies:
                try:
                    self._http.cookies.set(c["name"], c["value"], domain=c.get("domain", ""))
                except Exception:
                    pass

    @property
    def _api_base(self) -> str:
        return (self.context.api_base_url or "https://lift-api.vfsglobal.com").rstrip("/")

    def _headers(self, *, authenticated: bool = True) -> dict[str, str]:
        rc = self.context.route_config
        hdrs = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "clientsource": str(rc.get("clientsource", "WEB")),
            "route": str(rc.get("route_header", "")),
            "referer": f"{self.context.base_url.rstrip('/')}/",
        }
        if authenticated and self._authorize_token:
            hdrs["authorize"] = self._authorize_token
        return hdrs

    def _post(self, path: str, payload: dict[str, Any], *, authenticated: bool = True) -> tuple[int, dict[str, Any]]:
        res = self._http.post(
            f"{self._api_base}{path}",
            json=payload,
            headers=self._headers(authenticated=authenticated),
            timeout=30,
        )
        status = int(getattr(res, "status_code", 0))
        if status == 407:
            raise AdapterError("PROXY_AUTH_407", "Proxy authentication required (407).", retryable=True)
        if status == 403:
            raise AdapterError("WAF_CHALLENGE", f"WAF/Cloudflare challenge on {path} (403).", retryable=True)
        if status == 429:
            raise AdapterError("RATE_LIMITED", f"Rate limited on {path} (429).", retryable=True)
        if status == 401:
            raise AdapterError("ACCOUNT_INVALID", f"Unauthorized on {path} (401).", retryable=False)

        try:
            body = res.json()
        except Exception:
            body = {}
        body_dict = body if isinstance(body, dict) else {"_root": body}
        body_str = str(body_dict).lower()
        if "429001" in body_str or "access restricted for user id" in body_str:
            raise AdapterError(
                "ACCOUNT_RESTRICTED_429001",
                f"VFS User ID restricted (429001) on {path}. Quarantining account for 24h.",
                retryable=False,
            )
        return status, body_dict

    def authenticate(self) -> bool:
        if self._authorize_token:
            return True
        rc = self.context.route_config
        payload = {
            "username": self.account.username,
            "password": self.account.password,
            "countrycode": rc["country_code"],
            "missioncode": rc["mission_code"],
            "languageCode": rc.get("language_code", "en-US"),
            "captcha_version": rc.get("captcha_version", "cloudflare-v1"),
            "captcha_api_key": rc.get("captcha_token", ""),
        }
        status, body = self._post("/user/login", payload, authenticated=False)
        if status != 200 or not body.get("accessToken"):
            raise AdapterError("ACCOUNT_INVALID", f"VFS login failed (status={status}).", retryable=False)
        self._authorize_token = str(body["accessToken"])
        return True

    def discover(self, task: dict[str, Any]) -> OperationResult:
        rc = self.context.route_config
        targets = task.get("service_targets") or []
        findings: list[dict[str, Any]] = []

        for target in targets:
            vac_code = target.get("location_code") or (rc.get("vac_codes") or [""])[0]
            cat_code = target.get("category_code") or rc.get("default_category_code", "")
            sub_code = str(target.get("sub_category_code") or "").strip()
            # VFS CheckIsSlotAvailable uses sub-category code when present, else category code
            effective_cat = sub_code or cat_code
            payload = {
                "countryCode": rc["country_code"],
                "missionCode": rc["mission_code"],
                "vacCode": vac_code,
                "visaCategoryCode": effective_cat,
                "roleName": rc.get("role_name", "Individual"),
                "loginUser": self.account.username,
                "payCode": "",
            }
            status, body = self._post("/appointment/CheckIsSlotAvailable", payload)
            # Observed in VFS Japan: HTTP 409 means no slots / conflict state rather than fatal error
            if status == 409:
                findings.append({
                    "vac_code": vac_code,
                    "category_code": cat_code,
                    "sub_category_code": sub_code,
                    "available": False,
                    "status_code": 409,
                })
                continue
            earliest = body.get("earliestDate")
            slot_lists = body.get("earliestSlotLists") or []
            findings.append({
                "vac_code": vac_code,
                "category_code": cat_code,
                "sub_category_code": sub_code,
                "available": bool(earliest or slot_lists),
                "earliest_date": earliest,
                "slots_count": len(slot_lists) if isinstance(slot_lists, list) else 0,
            })

        return OperationResult(
            status="COMPLETED",
            provider_code=self.context.provider_code,
            route_code=self.context.route_code,
            operation="monitor",
            data={"findings": findings},
            evidence={"checked_targets": len(findings), "route_code": self.context.route_code},
        )

    @staticmethod
    def _to_vfs_date(raw_date: str) -> str:
        val = raw_date.strip()
        # Convert YYYY-MM-DD -> DD/MM/YYYY for VFS Lift API
        if len(val) == 10 and val[4] == "-" and val[7] == "-":
            yyyy, mm, dd = val.split("-")
            return f"{dd}/{mm}/{yyyy}"
        return val

    @staticmethod
    def _format_applicant(raw: dict[str, Any]) -> dict[str, Any]:
        """Map normalized CSV/SQLite client record to VFS Lift API applicantList payload."""
        if "firstName" in raw and "passportNumber" in raw:
            return dict(raw)
        gender_map = {"M": 1, "MALE": 1, "F": 2, "FEMALE": 2}
        nat_map = {"PK": "PAK", "IN": "IND", "AE": "ARE", "GB": "GBR", "US": "USA"}
        raw_gender = str(raw.get("gender", "M")).strip().upper()
        raw_nat = str(raw.get("nationality", "PAK")).strip().upper()
        return {
            "arn": "",
            "firstName": str(raw.get("firstname", "")).strip(),
            "lastName": str(raw.get("surname", "")).strip(),
            "gender": gender_map.get(raw_gender, 1),
            "dateOfBirth": VFSAdapter._to_vfs_date(str(raw.get("dateofbirth", ""))),
            "nationalityCode": nat_map.get(raw_nat, raw_nat),
            "passportNumber": str(raw.get("passportnumber", "")).strip(),
            "passportExpirtyDate": VFSAdapter._to_vfs_date(str(raw.get("passport_expiry", ""))),
            "emailId": str(raw.get("email", "")).strip(),
            "dialCode": str(raw.get("phone_prefix", "+92")).strip().lstrip("+"),
            "contactNumber": str(raw.get("phone_number", "")).strip(),
            "isEndorsedChild": False,
        }

    def _build_applicants_payload(
        self,
        vac_code: str,
        cat_code: str,
        applicants: list[dict[str, Any]],
    ) -> dict[str, Any]:
        rc = self.context.route_config
        return {
            "countryCode": rc["country_code"],
            "missionCode": rc["mission_code"],
            "centerCode": vac_code,
            "visaCategoryCode": cat_code,
            "languageCode": rc.get("language_code", "en-US"),
            "loginUser": self.account.username,
            "isEdit": False,
            "isWaitlist": False,
            "feeEntryTypeCode": "",
            "feeExemptionDetailsCode": "",
            "feeExemptionTypeCode": "",
            "juridictionCode": "",
            "regionCode": "",
            "applicantList": [self._format_applicant(a) for a in applicants],
        }

    def prewarm(self, task: dict[str, Any]) -> OperationResult:
        """Opportunistically pre-register applicant URN + fees before a slot drops."""
        rc = self.context.route_config
        target = (task.get("service_targets") or [{}])[0]
        vac_code = target.get("location_code") or (rc.get("vac_codes") or [""])[0]
        cat_code = target.get("category_code") or rc.get("default_category_code", "")

        app_status, app_body = self._post(
            "/appointment/applicants",
            self._build_applicants_payload(vac_code, cat_code, task.get("applicant_list") or []),
        )
        if app_status == 409 or not app_body.get("urn"):
            err_detail = app_body.get("error") or app_body.get("message") or app_body.get("status") or ""
            reason = f"http_{app_status}: {err_detail}" if err_detail else f"http_{app_status}_no_urn"
            return OperationResult(
                status="COMPLETED",
                provider_code=self.context.provider_code,
                route_code=self.context.route_code,
                operation="prewarm",
                data={"armed": False, "reason": reason},
            )
        urn = str(app_body["urn"])
        self._post(
            "/appointment/fees",
            {
                "countryCode": rc["country_code"],
                "missionCode": rc["mission_code"],
                "centerCode": vac_code,
                "languageCode": rc.get("language_code", "en-US"),
                "loginUser": self.account.username,
                "urn": urn,
            },
        )
        return OperationResult(
            status="COMPLETED",
            provider_code=self.context.provider_code,
            route_code=self.context.route_code,
            operation="prewarm",
            data={"armed": True, "urn": urn},
        )

    def execute(self, task: dict[str, Any]) -> OperationResult:
        rc = self.context.route_config
        target = (task.get("service_targets") or [{}])[0]
        vac_code = target.get("location_code") or (rc.get("vac_codes") or [""])[0]
        cat_code = target.get("category_code") or rc.get("default_category_code", "")

        urn = str(task.get("prewarmed_urn") or "").strip()
        if not urn:
            # 1. Register applicant(s) to obtain URN
            app_status, app_body = self._post(
                "/appointment/applicants",
                self._build_applicants_payload(vac_code, cat_code, task.get("applicant_list") or []),
            )
            if app_status == 409:
                raise AdapterError("PORTAL_SCHEMA_DRIFT", "Applicant registration returned 409 conflict.", retryable=True)
            urn = str(app_body.get("urn") or "").strip()
            if not urn:
                err_detail = app_body.get("error") or app_body.get("message") or ""
                raise AdapterError("PORTAL_SCHEMA_DRIFT", f"VFS /appointment/applicants did not return URN ({err_detail}).", retryable=False)

            # 2. Fetch fees
            self._post(
                "/appointment/fees",
                {
                    "countryCode": rc["country_code"],
                    "missionCode": rc["mission_code"],
                    "centerCode": vac_code,
                    "languageCode": rc.get("language_code", "en-US"),
                    "loginUser": self.account.username,
                    "urn": urn,
                },
            )

        # 3-5. Optional OTP stage (enabled on Japan/Austria; skipped on Netherlands where otp_policy.enabled=False)
        otp_source = "not_required"
        if self.context.otp_policy.enabled:
            otp_req_payload: dict[str, Any] = {
                "countryCode": rc["country_code"],
                "missionCode": rc["mission_code"],
                "centerCode": vac_code,
                "languageCode": rc.get("language_code", "en-US"),
                "loginUser": self.account.username,
                "OTP": "",
            }
            if self.context.otp_policy.requires_pre_otp_captcha:
                captcha_token = task.get("pre_otp_captcha_token")
                if not captcha_token:
                    raise AdapterError(
                        "CAPTCHA_REQUIRED",
                        f"Route '{self.context.route_code}' requires pre-OTP CAPTCHA token before calling /appointment/applicantotp.",
                        retryable=False,
                    )
                otp_req_payload["captcha_api_key"] = captcha_token
                otp_req_payload["captcha_version"] = rc.get("captcha_version", "cloudflare-v1")
                otp_req_payload["hcaptcha_api_key"] = captcha_token

            requested_at = datetime.now(timezone.utc)
            self._post("/appointment/applicantotp", otp_req_payload)

            if not self.otp_resolver:
                raise AdapterError("HITL_REQUIRED", "No OTP resolver configured for VFS OTP verification.", retryable=False)
            otp_resolution = self.otp_resolver.resolve(
                self.account,
                self.context.otp_policy,
                requested_at=requested_at,
            )
            otp_source = otp_resolution.source

            verify_payload = dict(otp_req_payload)
            verify_payload["OTP"] = otp_resolution.code
            verify_status, _ = self._post("/appointment/applicantotp", verify_payload)
            if verify_status != 200:
                raise AdapterError("OTP_TIMEOUT", f"OTP verification failed (status={verify_status}).", retryable=True)

        # 6. Calendar + Timeslot + Schedule (stop cleanly before payment!)
        cal_status, cal_body = self._post(
            "/appointment/calendar",
            {
                "countryCode": rc["country_code"],
                "missionCode": rc["mission_code"],
                "centerCode": vac_code,
                "fromDate": target.get("date_from", ""),
                "loginUser": self.account.username,
                "payCode": "",
            },
        )
        slot_date = target.get("date_from") or ((cal_body.get("calendars") or [{}])[0].get("date") if cal_status == 200 else "")
        _, ts_body = self._post(
            "/appointment/timeslot",
            {
                "countryCode": rc["country_code"],
                "missionCode": rc["mission_code"],
                "centerCode": vac_code,
                "slotDate": slot_date,
                "loginUser": self.account.username,
                "urn": urn,
            },
        )
        allocation_id = ((ts_body.get("slots") or [{}])[0]).get("allocationId", "")

        _, sched_body = self._post(
            "/appointment/schedule",
            {
                "countryCode": rc["country_code"],
                "centerCode": vac_code,
                "aurn": urn,
                "allocationId": allocation_id,
                "TnCConsentAndAcceptance": True,
                "CanVFSReachoutToApplicant": False,
            },
        )
        ref_no = sched_body.get("RequestRefNo")
        payment_url = sched_body.get("paymentUrl") or sched_body.get("PaymentUrl") or sched_body.get("redirectUrl")
        if not payment_url and sched_body.get("IsPaymentRequired") and sched_body.get("DigitalSignature"):
            payment_url = f"{self.context.base_url.rstrip('/')}/payment"
        if task.get("stop_before_payment", True) or sched_body.get("IsPaymentRequired"):
            raise PaymentCheckpointStopError(
                reference_number=ref_no,
                payment_url=payment_url,
                payment_payload={
                    "RequestRefNo": ref_no,
                    "DigitalSignature": sched_body.get("DigitalSignature"),
                    "IsPG2Enabled": sched_body.get("IsPG2Enabled"),
                    "TokenExpiryDate": sched_body.get("TokenExpiryDate"),
                },
            )

        return OperationResult(
            status="COMPLETED",
            provider_code=self.context.provider_code,
            route_code=self.context.route_code,
            operation="execute",
            data={"urn": urn, "reference_number": ref_no, "otp_source": otp_source},
            evidence={"request_ref_no": ref_no, "is_appointment_booked": sched_body.get("IsAppointmentBooked")},
        )

    def close(self) -> None:
        self._authorize_token = None
        super().close()
