"""Explicit, immutable execution context models (zero global portal env vars)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class OtpPolicy:
    enabled: bool = False
    user_consent_required: bool = True
    retrieval_priority: tuple[str, ...] = ("authorized_email", "webhook", "manual_hitl")
    requires_pre_otp_captcha: bool = False
    timeout_seconds: int = 120
    sender_allowlist: tuple[str, ...] = ()


@dataclass(frozen=True)
class PacingPolicy:
    min_delay_seconds: float = 2.0
    max_delay_seconds: float = 5.0
    active_days_by_service: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class PortalContext:
    domain_id: str
    provider_code: str
    adapter_key: str
    route_code: str
    base_url: str
    config_version: int
    api_base_url: str | None = None
    origin_region: str | None = None
    destination_region: str | None = None
    otp_policy: OtpPolicy = field(default_factory=OtpPolicy)
    pacing_policy: PacingPolicy = field(default_factory=PacingPolicy)
    route_config: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PortalContext":
        otp_raw = data.get("otp_policy") or {}
        pacing_raw = data.get("pacing_policy") or {}
        return cls(
            domain_id=data["domain_id"],
            provider_code=data["provider_code"],
            adapter_key=data["adapter_key"],
            route_code=data["route_code"],
            base_url=data["base_url"],
            api_base_url=data.get("api_base_url"),
            origin_region=data.get("origin_region"),
            destination_region=data.get("destination_region"),
            config_version=int(data["config_version"]),
            otp_policy=OtpPolicy(
                enabled=bool(otp_raw.get("enabled", False)),
                user_consent_required=bool(otp_raw.get("user_consent_required", True)),
                retrieval_priority=tuple(otp_raw.get("retrieval_priority", ("authorized_email", "webhook", "manual_hitl"))),
                requires_pre_otp_captcha=bool(otp_raw.get("requires_pre_otp_captcha", False)),
                timeout_seconds=int(otp_raw.get("timeout_seconds", 120)),
                sender_allowlist=tuple(otp_raw.get("sender_allowlist", ())),
            ),
            pacing_policy=PacingPolicy(
                min_delay_seconds=float(pacing_raw.get("min_delay_seconds", 2.0)),
                max_delay_seconds=float(pacing_raw.get("max_delay_seconds", 5.0)),
                active_days_by_service=dict(pacing_raw.get("active_days_by_service") or {}),
            ),
            route_config=dict(data.get("route_config") or {}),
        )


@dataclass
class AccountMaterial:
    """In-memory ephemeral credentials materialized strictly per active lease."""

    account_id: str
    username: str
    password: str
    proxy_string: str | None = None
    otp_auto_retrieval_consented: bool = False
    email_imap_host: str | None = None
    email_imap_port: int = 993
    email_username: str | None = None
    email_password: str | None = None

    def __repr__(self) -> str:
        return (
            f"AccountMaterial(account_id={self.account_id!r}, "
            f"otp_consented={self.otp_auto_retrieval_consented}, "
            f"has_proxy={bool(self.proxy_string)})"
        )
