# Cloud / VPS Deployment, Tenant Dashboard & Central Staff Auth Architecture

**Status:** Approved Architectural Direction (2026-12-02)  
**Scope:** Hosting `apps/control-plane` on a VPS while keeping local `.bat` Operator Consoles working seamlessly (zero proxies), evolving to full Cloud/VPS scale, Tenant Portal (`/app`) self-service modules, and centralizing Operator Console authentication on Control Plane staff accounts.  
**Related Docs:**
- [`p3.5-client-queue-and-deployment-plan.md`](./p3.5-client-queue-and-deployment-plan.md)
- [`payment-approval-roadmap.md`](./payment-approval-roadmap.md)
- [`otp-ingestion-architecture.md`](./otp-ingestion-architecture.md)
- [`session-handoff-2026-12-01.md`](./session-handoff-2026-12-01.md)

---

## 1. Two-Stage Rollout Topology

We separate hosting of the **Control Plane** (VPS first) from the **Execution Engine / Browser Worker** (local staff PC first -> VPS containers at scale):

### Stage 1 — Control Plane on VPS + Local Agency Operator Console (`.bat`)
- **Where Control Plane runs (`apps/control-plane`):** Hosted on a cloud VPS over HTTPS (`https://control.<domain>`, PostgreSQL + Redis recommended for concurrent tenants and webhooks).
- **Where Execution Engine runs (`apps/execution-engine`):** Each agency staff member launches `start-operator-console.bat` on their own office Windows workstation (`http://127.0.0.1:8088`).
- **Why local browsers here need NO proxies:**
  - Chrome CDP (`:9222+`) runs on the staff member's local residential/office ISP, avoiding datacenter IP WAF challenges and Cloudflare Turnstile blocks naturally.
  - Staff handle live **Kalixa / CCAvenue Payment** (`AWAITING_PAYMENT`) and manual CAPTCHAs directly on their local desktop Chrome window.
- **How it stays centrally governed:**
  - Local Operator Console points `ALAMIA_CONTROL_PLANE_URL=https://control.<domain>` with `ALAMIA_QUOTA_ENFORCEMENT=strict`.
  - Every staff sign-in, client intake (`HTTP 402`), booking lease reservation (`RESERVED` -> `AWAITING_PAYMENT` -> `BOOKED`), live playbook lookup (`/playbooks`), and OTP webhook fetch routes through the VPS Control Plane over HTTPS.

### Stage 2 — Full Cloud / VPS Scale (Control Plane + Worker Containers on VPS)
- **Topology Options:**
  - **Option A (Fastest from current codebase — 1 Worker Container per Agency):** Each tenant gets an isolated container running FastAPI (`--workers 1`) + Chromium (`Xvfb` + `x11vnc` + `noVNC`) + persistent `/app/data` volume, talking to central `apps/control-plane` over HTTPS.
  - **Option B (Unified `P4` SaaS Panel):** Move client queues, account pools, and alerts into Laravel central Postgres (`/app/{tenant}`) and run `apps/execution-engine` purely as headless background worker pods with streamed HITL browser views.
- **Staff Experience:** Zero `.bat` files, zero local installs, zero local Chrome flags.
- **Why Stage 2 REQUIRES Residential/Mobile Proxies + Remote Browser View:**
  - Datacenter VPS IPs (Hetzner, DigitalOcean, AWS, GCP) trigger Cloudflare Turnstile and VFS `429001` rate-limits aggressively -> clean Pakistan/country-matched **residential/mobile proxies** per account become mandatory.
  - VPS containers have no physical monitor -> **`Xvfb` + `noVNC`** (or WebRTC view) is required so operators can still pay (`iCheckout`/CCAvenue) or clear rare CAPTCHAs inside their browser tab.

---

## 2. Verified Code-Level Cloud Readiness Audit

*(Captured directly from inspecting the codebase on 2026-12-02 so future sessions do not need to re-audit from scratch.)*

### 2.1 Already Cloud-Ready
1. **Fail-Closed Control Plane Client ([`control_plane_client.py`](../../apps/execution-engine/src/alamia_automation/security/control_plane_client.py)):**
   - Configurable purely via env (`ALAMIA_CONTROL_PLANE_URL`, `ALAMIA_WORKER_API_TOKEN`, `ALAMIA_QUOTA_ENFORCEMENT=strict`, or operator credential exchange `ALAMIA_OPERATOR_EMAIL` / `ALAMIA_OPERATOR_PASSWORD` / `ALAMIA_TENANT_ID`).
   - Automatically points **Live Playbooks ↗** and `/api/v1/otp/latest` to the configured `ALAMIA_CONTROL_PLANE_URL`.
2. **Cross-Platform Chrome Discovery ([`server.py`](../../apps/execution-engine/src/alamia_automation/web/server.py)):**
   - `_find_chrome_executable()` already searches Windows paths first and falls back to `shutil.which("chrome" | "google-chrome" | "chromium" | "msedge")` on Linux.
3. **Fernet-Encrypted Vault & Per-Account Isolation ([`account_store.py`](../../apps/execution-engine/src/alamia_automation/queue/account_store.py)):**
   - Dual-pool accounts (`MONITOR` vs `BOOKER`) are encrypted at rest via `ALAMIA_LOCAL_VAULT_KEY`, and each account maps to an isolated Chrome profile (`data/chrome-profiles/account-{id}`) + deterministic CDP port (`9223+`).
4. **Remote Alerting & Hybrid OTP ([`notifier.py`](../../apps/execution-engine/src/alamia_automation/alerts/notifier.py), [`webhook_otp_client.py`](../../apps/execution-engine/src/alamia_automation/security/webhook_otp_client.py)):**
   - Outbound webhook & Twilio notifications run asynchronously alongside UI chimes; Control Plane `WebhookOtpProvider` works over HTTPS with instant manual interrupt (`POST /api/settings/otp-mode` + interruptible `abort_event`).

### 2.2 Concrete Gaps Before Stage 2 (Full VPS Worker Deployment)
1. **Operator Console Has No User Auth Gate (`HIGH` for Cloud, Also Needed for Stage 1 Multi-Staff):**
   - [`server.py`](../../apps/execution-engine/src/alamia_automation/web/server.py) currently binds `127.0.0.1:8088` without authentication on UI or `/api/*` routes. Host/port must be env-configurable (`0.0.0.0:8088` in container) and gated behind Control Plane staff auth (Section 4).
2. **Remote Browser Payment & CAPTCHA Viewing (`HIGH` for Stage 2):**
   - Stopping at `STOPPED_BEFORE_PAYMENT` assumes the operator can see Chrome `:9222` on screen. Cloud worker containers must bundle `Xvfb` + `x11vnc` + `noVNC` (`websockify`) behind authenticated HTTPS (`/vnc/`) and surface an **"Open Live Payment Browser ↗"** link on `AWAITING_PAYMENT` / `HITL` alerts.
3. **CDP Chrome Missing Residential Proxy Injection (`HIGH` for Stage 2):**
   - [`LiveBrowserSession`](../../apps/execution-engine/src/alamia_automation/browser/session_boot.py) only passes `proxy={"server": ...}` when launching Playwright *without* `cdp_url`.
   - [`_ensure_local_chrome_cdp`](../../apps/execution-engine/src/alamia_automation/web/server.py) currently launches Chrome `:9222+` **without** `--proxy-server=...` (and authenticated `user:pass@host:port` proxies require a local forwarder sidecar/helper since Chrome `--proxy-server` does not natively accept inline credentials cleanly without auth dialogs). Stage 1 local `.bat` needs zero proxies; Stage 2 must wire per-account `proxy_string` into `_ensure_local_chrome_cdp`.
4. **Inbound OTP Email Automation (`MEDIUM`):**
   - For unattended cloud Smart Poller runs, deploy Cloudflare Email Routing ([`infrastructure/cloudflare-otp-worker/worker.js`](../../infrastructure/cloudflare-otp-worker/worker.js)) or `tools/scripts/imap_otp_bridge.py` posting to `https://control.<domain>/api/v1/webhooks/otp/inbound`.
5. **Single-Worker Process Memory State (`MEDIUM` for Option A):**
   - `server.py` keeps `state.route_sessions`, `state.alerts`, and `hitl_otp_event` in process memory and uses daemon threads + SQLite. Option A containers MUST run `--workers 1` with persistent `/app/data` storage and explicit `ALAMIA_LOCAL_VAULT_KEY`; Option B (`P4`) replaces this with Redis/Postgres state.
6. **Container Packaging (`MEDIUM` for Stage 2):**
   - `infrastructure/docker/` and `infrastructure/deployment/` are currently empty, and `apps/execution-engine` has no `Dockerfile` yet (`apps/control-plane` already has `Dockerfile` and `docker-compose.yml`).

---

## 3. Control Plane Tenant Dashboard (`/app/{tenant}`) Architecture

**Existing Foundation in `apps/control-plane`:**
- [`TenantPanelProvider`](../../apps/control-plane/app/Providers/Filament/TenantPanelProvider.php) already serves `/app/{tenant}` with Spatie team-scoped tenancy (`InitializeTenancyForFilament`), `TenantDashboard`, workspace settings, and `App\Filament\Tenant\Resources\Identity` user management.
- Super Admin (`/admin`) manages global tenants, quotas (`RouteQuota`), worker tokens (`WorkerClient`), booking leases (`BookingLease`), country playbooks (`CountryPlaybook`), and CMS pages.

### 3.1 Immediate Tenant Dashboard Scope — **Staff Account & Session Management**
Tenants (e.g., KamalExpress owner/manager) log into `https://control.<domain>/app/{tenant}` to manage their own agency staff cleanly without touching Super Admin:
1. **Staff Accounts (`User` + `TenantMembership`):**
   - Create/invite staff users scoped to the tenant (`status`: `active` / `suspended`, role: `tenant_admin` or `operator`).
   - Reset passwords or suspend/deactivate a staff member in one click.
   - Zero cross-tenant visibility enforced via `TenantMembership` + Spatie `setPermissionsTeamId($tenant->id)`.
2. **Active Operator Console Sessions (`WorkerClient` View):**
   - List active/revoked `WorkerClient` sessions belonging to that tenant (staff owner, device label, `token_prefix`, `last_seen_at`, `status`).
   - Allow tenant admins to **Revoke** any lost or former staff laptop session immediately — propagating fail-closed (`WORKER_REVOKED`) to that staff member's local `.bat` console.

### 3.2 Planned Tenant Dashboard Modules (Next Iterations)
As tenants onboard beyond pilot, expand `/app/{tenant}` with:
1. **Available Quota & Usage Ledger:**
   - Country-by-country read-only view of `RouteQuota` (`route_code`, `enabled`, `quota_total`, `quota_reserved`, `quota_used`, `remaining`, `expires_at`).
   - Self-serve quota top-up requests / billing checkout integration.
2. **Booking Leases & Payment Tracking:**
   - Tenant-scoped live feed of `BookingLease` rows (`RESERVED`, `AWAITING_PAYMENT` with `RequestRefNo`, `BOOKED`, `FAILED`, `NO_SLOTS`) attributed to the staff operator who initiated each booking.
3. **Capped Virtual Card & Escrow Management** *(aligned with [`payment-approval-roadmap.md`](./payment-approval-roadmap.md)):*
   - Agency escrow/wallet balance & minimum-balance intake checks.
   - Issue/manage **spend-capped single-use or per-booking virtual cards** (max amount, currency, merchant lock e.g. VFS/Kalixa/CCAvenue, expiry) via PCI-DSS card-issuing provider tokens (never storing raw PAN/CVV in Control Plane DB).
   - View per-booking card authorization logs and signed client payment-execution mandates.
4. **OTP Delivery Health (Masked):**
   - Read-only `modules/OtpGateway` log per agency mailbox showing inbound OTP arrivals, detected country route, cooldown locks, and `AVAILABLE / CONSUMED / EXPIRED` status (raw OTP values always masked).

---

## 4. Centralizing Operator Console Auth on Control Plane Staff Accounts (Next Milestone)

**Current State (2026-12-02):**
- `POST /api/v1/workers/token` ([`WorkerTokenController`](../../apps/control-plane/app/PortalControl/Http/Controllers/WorkerTokenController.php)) already validates `App\Models\User` credentials + active `TenantMembership` (or active `SuperAdmin`) + active `Tenant` and mints a `WorkerClient` bearer token.
- `ControlPlaneClient` ([`control_plane_client.py`](../../apps/execution-engine/src/alamia_automation/security/control_plane_client.py)) currently reads credentials/tokens from `.env` (`ALAMIA_OPERATOR_EMAIL`, `ALAMIA_OPERATOR_PASSWORD`, `ALAMIA_WORKER_API_TOKEN`).

**Next Engineering Update — Staff Login Flow in Operator Console (`apps/execution-engine` + `apps/control-plane`):**
1. **Attribute `WorkerClient` to Staff `User` (`apps/control-plane`):**
   - Add nullable `user_id` foreign key on `portal_worker_clients` populated in `WorkerTokenController::issue()`.
   - When verifying tokens in `AuthenticateWorkerClient` middleware, reject cleanly (`403 STAFF_SUSPENDED`) if the linked user's `TenantMembership` is no longer `active` (even before explicit `WorkerClient` revocation).
2. **Interactive Staff Login Gate in Operator Console (`apps/execution-engine`):**
   - Ship `.bat` package with **only** `ALAMIA_CONTROL_PLANE_URL=https://control.<domain>` (and `ALAMIA_QUOTA_ENFORCEMENT=strict`) — **zero hardcoded passwords or shared static tokens in `.env`**.
   - On opening `http://127.0.0.1:8088`, if no valid authenticated worker token/session is active, show a **Staff Sign-In modal/screen** prompting for the staff member's **Control Plane Email & Password** (plus optional Tenant slug if the staff belongs to multiple agencies).
   - Operator Console exchanges those credentials once via `POST {ALAMIA_CONTROL_PLANE_URL}/api/v1/workers/token`, caches the issued `WorkerClient` token locally in `data/` (per signed-in staff session), displays the signed-in staff name + tenant + quota badge in the header (`KamalExpress · Staff: <name> · JP: X/Y`), and gates UI/API actions behind a signed local session cookie (with explicit **Sign Out / Switch Staff** button).
   - Keep env-based auth (`ALAMIA_WORKER_API_TOKEN` / `ALAMIA_OPERATOR_EMAIL` + `PASSWORD`) supported optionally for headless CLI / automated E2E runners.
