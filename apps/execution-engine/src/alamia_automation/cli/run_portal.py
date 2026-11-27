"""Generic, route-driven Alamia Automation Runner CLI.

Works with ANY registered domain pack and route.json (VFS Japan, Netherlands,
Austria, Australia, GVC Greece, etc.) — zero hardcoded countries or portals.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[5]
for extra_path in (
    REPO_ROOT / "apps" / "execution-engine" / "src",
    REPO_ROOT / "packages" / "sdk-python" / "src",
    REPO_ROOT / "domains" / "visa-appointments",
):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from alamia_contracts import validate_contract
from alamia_automation.browser.session_boot import LiveBrowserSession
from alamia_automation.cli.client_loader import load_clients
from alamia_automation.context.portal_context import AccountMaterial, PortalContext
from alamia_automation.registry.adapter_registry import AdapterRegistry
from alamia_automation.runtime.executor import TaskExecutor
from alamia_automation.security.otp_provider import (
    AuthorizedEmailOtpProvider,
    CompositeOtpResolver,
    ManualHitlOtpProvider,
    WebhookOtpProvider,
)
from alamia_automation.security.webhook_otp_client import build_webhook_otp_fetcher
from adapters.register import register_visa_domain_adapters


def load_route_context(route_path: Path) -> PortalContext:
    raw = json.loads(route_path.read_text(encoding="utf-8"))
    validate_contract("PortalContext", raw)
    return PortalContext.from_dict(raw)


def load_local_env(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from local .env if present (without overriding existing env)."""
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip())


def load_runner_config(config_path: Path | None) -> dict[str, Any]:
    if config_path is None:
        return {}
    if not config_path.exists():
        raise FileNotFoundError(f"Runner config not found: {config_path}")
    return json.loads(config_path.read_text(encoding="utf-8"))


def build_otp_resolver(cfg: dict[str, Any], *, interactive: bool = True) -> CompositeOtpResolver:
    providers = []
    otp_cfg = cfg.get("otp") or {}
    webhook_url = otp_cfg.get("webhook_poll_url")
    if webhook_url:
        fetcher = build_webhook_otp_fetcher(
            webhook_url,
            api_token=otp_cfg.get("webhook_api_token"),
            timeout_seconds=int(otp_cfg.get("timeout_seconds", 90)),
        )
        providers.append(WebhookOtpProvider(fetcher))

    # Low-priority optional IMAP provider (only used if configured & consented)
    providers.append(AuthorizedEmailOtpProvider())

    # Required HITL fallback for operators without webhook/email forwarding
    if interactive:
        providers.append(ManualHitlOtpProvider(lambda acct_id: input(f"[HITL OTP] Enter verification code for {acct_id}: ").strip() or None))
    else:
        providers.append(ManualHitlOtpProvider(None))

    return CompositeOtpResolver(providers)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Alamia Automation — Generic Route-Driven Portal Runner CLI")
    parser.add_argument("--route", type=Path, required=True, help="Path to route.json (e.g. domains/visa-appointments/routes/vfs-japan/route.json)")
    parser.add_argument("--config", type=Path, default=None, help="Optional local runner config JSON (falls back to apps/execution-engine/.env)")
    parser.add_argument("--clients", type=Path, default=None, help="Path to clients.csv or clients.json (required for execute mode)")
    parser.add_argument("--mode", choices=["monitor", "execute"], default="monitor", help="Execution operation mode")
    parser.add_argument("--browser-boot", action="store_true", help="Launch Playwright browser to boot authenticated session before API run")
    parser.add_argument("--cdp-url", type=str, default=None, help="Optional Chrome CDP URL (e.g. http://127.0.0.1:9222) to open login inside your existing visible Chrome")
    parser.add_argument("--headless", action="store_true", help="Run Playwright browser-boot in headless mode")
    parser.add_argument("--dry-run", action="store_true", help="Validate route, config, adapter registration, and clients without external calls")
    args = parser.parse_args(argv)

    load_local_env(REPO_ROOT / "apps" / "execution-engine" / ".env")
    context = load_route_context(args.route)
    cfg = load_runner_config(args.config)
    clients = load_clients(args.clients) if args.clients else []

    if args.mode == "execute" and not clients:
        raise ValueError("--clients (.csv or .json) is required when --mode=execute.")

    registry = AdapterRegistry()
    register_visa_domain_adapters(registry)
    if not registry.is_registered(context.adapter_key):
        raise ValueError(f"Adapter '{context.adapter_key}' is not registered.")

    acct_cfg = cfg.get("account") or {}
    otp_cfg = cfg.get("otp") or {}
    if not otp_cfg.get("webhook_poll_url") and os.getenv("OTP_WEBHOOK_POLL_URL"):
        cfg["otp"] = {
            "webhook_poll_url": os.getenv("OTP_WEBHOOK_POLL_URL"),
            "webhook_api_token": os.getenv("OTP_WEBHOOK_API_TOKEN") or None,
            "timeout_seconds": int(otp_cfg.get("timeout_seconds", 90)),
        }

    account = AccountMaterial(
        account_id=str(acct_cfg.get("account_id") or os.getenv("VFS_PORTAL_ACCOUNT_ID", "local-acct-1")),
        username=str(acct_cfg.get("username") or os.getenv("VFS_PORTAL_USERNAME", "")),
        password=str(acct_cfg.get("password") or os.getenv("VFS_PORTAL_PASSWORD", "")),
        proxy_string=acct_cfg.get("proxy_string") or os.getenv("VFS_PROXY_STRING") or None,
        otp_auto_retrieval_consented=bool(
            acct_cfg.get("otp_auto_retrieval_consented")
            if "otp_auto_retrieval_consented" in acct_cfg
            else os.getenv("VFS_OTP_AUTO_RETRIEVAL_CONSENTED", "false").lower() in ("true", "1", "yes")
        ),
        email_imap_host=acct_cfg.get("email_imap_host"),
        email_imap_port=int(acct_cfg.get("email_imap_port", 993)),
        email_username=acct_cfg.get("email_username"),
        email_password=acct_cfg.get("email_password"),
    )

    if args.dry_run:
        summary = {
            "dry_run": True,
            "route_code": context.route_code,
            "provider_code": context.provider_code,
            "adapter_key": context.adapter_key,
            "base_url": context.base_url,
            "otp_enabled": context.otp_policy.enabled,
            "otp_requires_pre_captcha": context.otp_policy.requires_pre_otp_captcha,
            "clients_loaded": len(clients),
            "mode": args.mode,
        }
        print(json.dumps(summary, indent=2))
        return 0

    resolver = build_otp_resolver(cfg, interactive=sys.stdin.isatty())
    executor = TaskExecutor(registry=registry, otp_resolver=resolver)

    first_client = clients[0] if clients else {}
    vac_codes = context.route_config.get("vac_codes") or []
    default_cat = context.route_config.get("default_category_code", "")
    if first_client.get("location_code"):
        targets = [{
            "service_code": f"{first_client.get('location_code')}:{first_client.get('category_code', default_cat)}",
            "location_code": first_client.get("location_code"),
            "category_code": first_client.get("category_code") or default_cat,
            "date_from": first_client.get("date_from", ""),
            "date_to": first_client.get("date_to", ""),
        }]
    elif vac_codes:
        targets = [
            {"service_code": f"{v}:{default_cat}", "location_code": v, "category_code": default_cat}
            for v in vac_codes
        ]
    else:
        targets = [{"service_code": "default"}]

    task: dict[str, Any] = {
        "operation": args.mode,
        "stop_before_payment": True,
        "service_targets": targets,
        "applicant_list": clients,
    }

    if args.browser_boot:
        with LiveBrowserSession(context, account, headless=args.headless, cdp_url=args.cdp_url, keep_tab_open=True) as session:
            print(f"[browser-boot] Authenticated (token_captured={bool(session.auth_token)}, cookies={len(session.cookies)}, headers={list(session.observed_headers.keys())})", flush=True)
            adapter_kwargs: dict[str, Any] = {
                "http_client": session.http_client,
                "pre_auth_token": session.auth_token,
                "pre_auth_cookies": session.cookies,
            }
            result = executor.run(context, account, task, adapter_kwargs=adapter_kwargs)
    else:
        result = executor.run(context, account, task)
    print(json.dumps({
        "status": result.status,
        "provider_code": result.provider_code,
        "route_code": result.route_code,
        "operation": result.operation,
        "error_code": result.error_code,
        "message": result.message,
        "data": result.data,
    }, indent=2))
    return 0 if result.status in ("COMPLETED", "STOPPED_BEFORE_PAYMENT") else 1


if __name__ == "__main__":
    sys.exit(main())
