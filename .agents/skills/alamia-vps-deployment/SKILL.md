---
name: alamia-vps-deployment
description: >-
  Standard operating procedure for deploying the Alamia Multiportal Automation SaaS Control Plane on the Alamia Hetzner
  VPS using Portainer Stacks, the shared alamia-network, webdevops/php-nginx:8.3-alpine, and Cloudflare Zero Trust
  Tunnels, while local staff Execution Engines connect over HTTPS.
---

# Alamia VPS Deployment Skill (`Alamia Multiportal Automation SaaS`)

This skill prescribes the exact deployment architecture and conventions for hosting the **Alamia Control Plane** (`apps/control-plane`) on the Alamia Hetzner VPS using Docker, Portainer Stacks, and Cloudflare Tunnels, while staff workstations run `apps/execution-engine` locally via `start-operator-console.bat`.

---

## 1. Core Architectural Rules

### Rule 1: Shared External Network (`alamia-network`) & Dynamic Network Aliases
All Portainer stacks on the VPS must attach to the pre-existing external Docker bridge network with dynamic aliases so multiple Alamia projects on the same host never collide on `db`, `postgres`, or `redis`:
```yaml
networks:
  alamia-network:
    external: true
```
Database/cache services must declare an alias matching `${DB_HOST}`:
```yaml
  postgres:
    image: postgres:16-alpine
    networks:
      alamia-network:
        aliases:
          - ${DB_HOST:-alamia-cp-postgres}
```

### Rule 2: Loopback-Only Host Port Publishing (`127.0.0.1`)
- **`control-plane` container**: Must publish **only to loopback (`127.0.0.1`)** on a dedicated unassigned port (default `8008` so it does not collide with `8000` or `8005` on the VPS):
  ```yaml
  ports:
    - "127.0.0.1:${CONTROL_PLANE_PORT:-8008}:80"
  ```
  > [!IMPORTANT]
  > Never bind to `0.0.0.0` (e.g. `"8008:80"`). Docker bypasses UFW rules by default; binding `0.0.0.0` exposes the origin directly and bypasses Cloudflare WAF/Zero Trust.
- **Auxiliary services (`postgres`, `scheduler`)**: **NEVER** publish host ports (`5432`, etc.). Internal traffic resolves over `alamia-network` via `${DB_HOST:-alamia-cp-postgres}:5432`.

### Rule 3: Cloudflare Tunnel Routing & API WAF Rule
- In **Cloudflare Zero Trust -> Networks -> Tunnels**, route the public hostname (e.g. `control.alamiaai.com`) to loopback:
  - **Service Type**: `HTTP`
  - **URL**: `http://localhost:8008` (matching `CONTROL_PLANE_PORT`)
- **WAF / Bot Fight Mode**: Ensure `/api/*` (`POST /api/v1/workers/token`, `GET /api/v1/license/status`, `POST /api/v1/bookings/*`, `POST /api/webhooks/otp/inbound`) is skipped from interactive JS/CAPTCHA challenges so non-browser Operator Consoles and OTP webhooks connect cleanly.

---

## 2. Multi-Stage Dockerfile Pipeline (`apps/control-plane/Dockerfile.vps`)

Avoid compiling PHP extensions from source on Alpine (which takes ~8 minutes and inflates build cache). Use a 3-stage pipeline:
1. **Composer Builder (`composer:2`)**:
   - Copies `composer.json`, `composer.lock`, `packages/`, and `modules/` and runs `composer install --no-dev --prefer-dist --no-interaction --optimize-autoloader --no-scripts`.
2. **Node.js Builder (`node:22-alpine`)**:
   - Copies `package*.json` (and `.npmrc` if present) and runs `npm ci` (fallback `--legacy-peer-deps`) + `npm run build` to produce `public/build`.
3. **Production Runtime (`webdevops/php-nginx:8.3-alpine`)**:
   - Pre-bundles PHP 8.3 FPM, Nginx, Supervisor, `pdo_pgsql`, `pdo_sqlite`, `intl`, `bcmath`, `zip`, `opcache`, and `pcntl`.
   - Sets `WEB_DOCUMENT_ROOT=/app/public`.
   - Copies application source, `vendor/` from stage 1, and `public/build` from stage 2.
   - Normalizes LF line endings on `docker-entrypoint-vps.sh` (`sed -i 's/\r$//'`).

---

## 3. Zero-Touch Container Startup (`docker-entrypoint-vps.sh`)

Never require manual SSH steps on first boot:
1. Ensure `/app/storage/*` and `/app/bootstrap/cache` exist and are owned by `application:application` (`775`).
2. **Auto-generate & persist `APP_KEY`**: If `APP_KEY` env var is blank, read `/app/storage/app/.app_key` (persisted on the `cp_storage` volume) or generate `base64:<32-bytes>` once and save it (`chmod 600`), so sessions and encrypted tokens survive container redeploys.
3. Link `public/storage` if missing.
4. Wait for PostgreSQL (`RETRIES=15`) and run `php artisan migrate --force`.
5. Sync country playbooks (`php artisan alamia:sync-playbooks`) when `ALAMIA_DOMAINS_PATH` is mounted.
6. Run `php artisan optimize` (config/route/view cache).
7. Hand off to `exec /entrypoint supervisord` (for `control-plane`) or `exec "$@"` (for `scheduler` running `php artisan schedule:work` to execute `alamia:expire-stale-leases` every minute).

---

## 4. Reverse Proxy & HTTPS Trust (`bootstrap/app.php` & `AppServiceProvider.php`)

Because `cloudflared` terminates TLS at Cloudflare's edge and forwards HTTP internally:
- `apps/control-plane/bootstrap/app.php` configures `$middleware->trustProxies(at: env('TRUSTED_PROXIES', '*'))` so `X-Forwarded-Proto`, `X-Forwarded-Host`, and `CF-Connecting-IP` / `X-Forwarded-For` are honored.
- `apps/control-plane/app/Providers/AppServiceProvider.php` forces `URL::forceScheme('https')` whenever `APP_URL` starts with `https://`.

---

## 5. Portainer Stack Deployment Checklist

1. **Ensure shared network exists once on VPS**: `docker network create alamia-network` (already present on Alamia Hetzner VPS).
2. **Portainer -> Stacks -> Add stack -> Repository**:
   - **Repository URL:** `https://github.com/AlamiaSoft/Alamia-Multiportal-Automation-Saas`
   - **Reference:** `refs/heads/main`
   - **Compose path:** `portainer-stack.yml`
3. **Environment variables (Advanced mode)** — `APP_KEY` is optional (auto-generated & persisted in `cp_storage` if omitted):
   ```ini
   APP_URL=https://control.yourdomain.com
   CONTROL_PLANE_PORT=8008
   DB_HOST=alamia-cp-postgres
   DB_DATABASE=alamia_control_plane
   DB_USERNAME=alamia
   DB_PASSWORD=REPLACE_WITH_STRONG_PASSWORD
   ALAMIA_MCP_ADMIN_TOKEN=REPLACE_WITH_STRONG_MCP_TOKEN
   ALAMIA_OTP_WEBHOOK_SECRET=REPLACE_WITH_STRONG_OTP_SECRET
   ```
4. **Deploy the stack**, then seed Super Admin / initial tenant once via Portainer Console:
   ```bash
   php artisan db:seed
   ```
5. **Local Staff Workstations**: Set `ALAMIA_CONTROL_PLANE_URL=https://control.yourdomain.com` in `apps/execution-engine/.env` and launch `start-operator-console.bat`.
