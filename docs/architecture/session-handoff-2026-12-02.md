# Session Handoff — 2026-12-02

**Primary Focus:** Tenant Governance (`modules/PortalControl`), Governance Control Separation (Commercial License vs. Force Logout vs. Staff Login Disable), Central Operator Console Auth, Hetzner VPS + Portainer + Cloudflare Tunnel Deployment (`https://automate.alamiaconnect.com`), and Intelligent Cloudflare OTP Email Worker (`alamia-otp-forwarder`).

---

## 1. Completed Milestones

### A. `modules/PortalControl` DDD Module & Tenant Governance
- **Tenant Dashboard (`/app/{tenant}`):** Built tenant-scoped resources and overview metrics ([TenantPortalMetricsQuery](file:///../../apps/control-plane/modules/PortalControl/src/Queries/TenantPortalMetricsQuery.php), [StaffMemberResource](file:///../../apps/control-plane/app/Filament/Tenant/Resources/Identity/StaffMemberResource.php), [TenantQuotaResource](file:///../../apps/control-plane/app/Filament/Tenant/Resources/PortalControl/TenantQuotaResource.php), [TenantBookingLeaseResource](file:///../../apps/control-plane/app/Filament/Tenant/Resources/PortalControl/TenantBookingLeaseResource.php), [TenantWorkerSessionResource](file:///../../apps/control-plane/app/Filament/Tenant/Resources/PortalControl/TenantWorkerSessionResource.php)).
- **RBAC & Auto-Tenant Routing:**
  - Removed the manual tenant slug requirement from web login ([AuthController](file:///../../apps/control-plane/app/Http/Controllers/AuthController.php)) and Operator Console login ([WorkerTokenController](file:///../../apps/control-plane/app/PortalControl/Http/Controllers/WorkerTokenController.php)).
  - Restricted `StaffMemberResource` and `TenantWorkerSessionResource` strictly to Tenant Owners / Admins via `User::isTenantAdmin()` (regular `operator` role receives `403`).
  - Fixed `User` `#[Fillable]` to include `email_verified_at` and `external_id`, and `Tenant::getRouteKeyName()` to return `'id'` so `/admin/tenants` works cleanly without `external_id`.

### B. Governance Separation: License Control vs. Force Logout vs. Staff Login Disable
- **Agency Commercial License (Root Admin only — `/admin/tenants`):** [Tenant](file:///../../apps/control-plane/packages/alamia-core/src/Tenant/Models/Tenant.php), [RevokeTenantLicenseAction](file:///../../apps/control-plane/modules/PortalControl/src/Actions/RevokeTenantLicenseAction.php), [RestoreTenantLicenseAction](file:///../../apps/control-plane/modules/PortalControl/src/Actions/RestoreTenantLicenseAction.php) enforce `LICENSE_REVOKED` (suspended/cancelled) and `LICENSE_EXPIRED` (expired trial/subscription) fail-closed across all worker APIs and new logins.
- **Force Logout (Root Admin & Agency Owner):** Terminates active `WorkerClient` sessions (`SESSION_FORCE_LOGGED_OUT` / `WORKER_REVOKED`, `revoked_reason = force_logout`) with `->poll('5s')` live table refresh; staff can sign back in fresh unless their login or agency license is disabled.
- **Disable Staff Login (Agency Owner `/app/{tenant}/staff`):** [ToggleStaffMembershipStatusAction](file:///../../apps/control-plane/modules/PortalControl/src/Actions/ToggleStaffMembershipStatusAction.php) revokes active worker sessions (`staff_disabled`) and blocks both `/login` and `POST /api/v1/workers/token` (`STAFF_SUSPENDED`).
- **Execution Engine Auto-Lockout:** [control_plane_client.py](file:///../../apps/execution-engine/src/alamia_automation/security/control_plane_client.py), [server.py](file:///../../apps/execution-engine/src/alamia_automation/web/server.py), and [index.html](file:///../../apps/execution-engine/src/alamia_automation/web/static/index.html) automatically clear cached tokens, stop `SmartPoller`, redact PII, and re-open the Staff Sign-In modal with the specific lockout notice.

### C. Hetzner VPS + Portainer + Cloudflare Tunnel Deployment (`https://automate.alamiaconnect.com`)
- **Skill & Docs:** Added [alamia-vps-deployment](file:///../../.agents/skills/alamia-vps-deployment/SKILL.md) and [vps-cloudflare-tunnel.md](file:///../../docs/deployment/vps-cloudflare-tunnel.md).
- **Production Stack ([portainer-stack.yml](file:///../../portainer-stack.yml), [Dockerfile.vps](file:///../../apps/control-plane/Dockerfile.vps), [docker-entrypoint-vps.sh](file:///../../apps/control-plane/docker/docker-entrypoint-vps.sh)):**
  - Multi-stage `composer:2` + `node:22-alpine` + `webdevops/php-nginx:8.3-alpine` image with Filament assets published, `domains/` baked into `/var/www/domains`, and `supervisord` running `laravel-scheduler` (`alamia:expire-stale-leases` every minute).
  - Auto-generates and persists `APP_KEY` in `/app/storage/app/.app_key`, runs `migrate --force`, syncs all 5 country playbooks (`gvc-pk-gr`, `vfs-pk-at`, `vfs-pk-hu`, `vfs-pk-jp`, `vfs-pk-nl`), and auto-seeds `MarketingSeeder`, `SuperAdmin`, and default `kamal-express` tenant + quota + staff (`zeeshan@kamalexpress.local`, `staff@kamalexpress.local`) on empty DBs.
  - Fixed Linux case-sensitivity in [config/modules.php](file:///../../apps/control-plane/config/modules.php) (`base_path('modules')`) and widened `hero_sections.sub_headline` to `text` for PostgreSQL ([migration](file:///../../apps/control-plane/database/migrations/2026_12_02_100003_alter_hero_sections_sub_headline_to_text.php)).
  - Configured `trustProxies` and `URL::forceScheme('https')` for Cloudflare Tunnel; connected local Operator Console (`apps/execution-engine/.env`) to `https://automate.alamiaconnect.com` and verified live booking execution (`vfs-pk-jp`, `Ali Raza` saved up to OTP Gate).

### D. Intelligent Cloudflare OTP Email Worker (`alamia-otp-forwarder`)
- Updated [worker.js](file:///../../infrastructure/cloudflare-otp-worker/worker.js) to filter against the real VFS OTP format ([otp-email.txt](file:///../../email-format/otp-email.txt) — `donotreply@vfshelpline.com`, `"One Time Password"`, `Website: https://visa.vfsglobal.com/...`), handle all countries generically, ignore non-OTP portal emails, and log Gmail forwarding confirmation links (`forwarding-noreply@google.com`).
- Installed Wrangler locally in [infrastructure/cloudflare-otp-worker/package.json](file:///../../infrastructure/cloudflare-otp-worker/package.json) and deployed **`alamia-otp-forwarder`** (`https://alamia-otp-forwarder.amr-shah.workers.dev`, Version `fb1598e2-5622-473c-8bc4-a1df39460d21`).

---

## 2. Key Commits Today (`main`)
- `4f2e13f` — `feat(portal-control): tenant staff governance, license vs force-logout separation, and VPS Portainer CF-tunnel stack`
- `57771cd` — `feat(deploy): adapt alamia-vps-deployment skill & multi-stage Portainer stack for Hetzner VPS`
- `9f5b029` — `fix(deploy): self-contained bridge network and single-container supervisor scheduler for Portainer`
- `f278447` — `fix(deploy): fix storage/bootstrap ownership after artisan optimize and log to stderr`
- `7a9c67e` — `fix(modules): use lowercase modules path in config/modules.php for Linux case-sensitivity`
- `01332ca` — `feat(deploy): auto-seed empty database on first VPS container boot`
- `52aef48` — `fix(deploy): widen hero_sections.sub_headline to text for Postgres & bake domains into image`
- `9ef4387` — `fix(deploy): publish Filament CSS/JS/font assets in Dockerfile.vps`
- `c1cad1e` — `feat(seed): seed default kamal-express tenant, quota, and staff on initial VPS boot`

---

## 3. Next Session Action Items
1. **Set Cloudflare Worker Secret:** Run `cd infrastructure/cloudflare-otp-worker && npm run secret` (`ALAMIA_WEBHOOK_SECRET`) to match `ALAMIA_OTP_WEBHOOK_SECRET` in Portainer on `https://automate.alamiaconnect.com`.
2. **Wire Cloudflare Email Routing + Gmail Filter:**
   - Create an Email Routing rule in Cloudflare Dashboard (e.g. `otp@<your-cf-domain>` -> **Send to a Worker** -> `alamia-otp-forwarder`).
   - Add forwarding address in Zeeshan's Gmail (`kamalexpress094@gmail.com`), confirm via `npm run tail` logs, and create filter `from:(vfshelpline.com OR vfsglobal.com) "One Time Password"` -> Forward.
3. **Cloudflare WAF Skip Rule:** Ensure `/api/*` on `automate.alamiaconnect.com` bypasses interactive JS/CAPTCHA challenges for Operator Consoles and OTP webhooks.
4. **Harden Production Credentials:** Change seeded default passwords (`admin@alamia.io`, `zeeshan@kamalexpress.local`, `staff@kamalexpress.local`) and default tokens (`ALAMIA_MCP_ADMIN_TOKEN`, `ALAMIA_OTP_WEBHOOK_SECRET`) in Portainer.
