# Alamia Control Plane — VPS + Cloudflare Tunnel Deployment Guide

This guide deploys the **Alamia Control Plane** (`apps/control-plane`) on a Linux VPS behind a **Cloudflare Tunnel (`cloudflared`)**, keeping the VPS origin bound strictly to `127.0.0.1:8000` (no public HTTP/HTTPS ports opened on the firewall) while local agency staff PCs run `start-operator-console.bat` against `https://control.yourdomain.com`.

---

## 1. Prerequisites on the VPS

- Docker Engine + Docker Compose v2 (`docker compose version`)
- A Cloudflare-managed domain (e.g. `control.yourdomain.com`)
- Either a host-installed `cloudflared` daemon or a Cloudflare Tunnel token for Docker (`--profile tunnel`)

---

## 2. Configure Control Plane Environment

On the VPS inside `apps/control-plane`:

```bash
cp .env.vps.example .env.vps
```

Edit `.env.vps` and set:

1. `APP_URL=https://control.yourdomain.com` (no trailing slash)
2. `APP_KEY=` — generate once after image build or locally with `php -r "echo 'base64:'.base64_encode(random_bytes(32)).PHP_EOL;"`
3. Strong random values for:
   - `DB_PASSWORD`
   - `ALAMIA_MCP_ADMIN_TOKEN`
   - `ALAMIA_OTP_WEBHOOK_SECRET`
4. Keep `TRUSTED_PROXIES=*` and `SESSION_SECURE_COOKIE=true` so Laravel/Filament trust Cloudflare's `X-Forwarded-Proto: https` and `CF-Connecting-IP` / `X-Forwarded-For` headers cleanly.

---

## 3. Deploy via Portainer Stack (Recommended — GitHub URL)

In **Portainer -> Stacks -> Add stack**:

1. **Name:** `alamia-control-plane`
2. **Build method:** **Repository**
3. **Repository URL:** `https://github.com/<your-org>/Alamia-Multiportal-Automation-Saas`
4. **Reference:** `refs/heads/main` (or your target branch)
5. **Compose path:** `portainer-stack.yml`
6. **Environment variables** (click **Advanced mode** and paste):
   ```ini
   APP_URL=https://control.yourdomain.com
   APP_KEY=base64:REPLACE_WITH_GENERATED_KEY
   DB_PASSWORD=REPLACE_WITH_STRONG_PG_PASSWORD
   ALAMIA_MCP_ADMIN_TOKEN=REPLACE_WITH_STRONG_MCP_TOKEN
   ALAMIA_OTP_WEBHOOK_SECRET=REPLACE_WITH_STRONG_OTP_SECRET
   ```
   *(If `cloudflared` runs inside a separate Docker bridge container rather than on the VPS host, either add `BIND_HOST=0.0.0.0` or attach `control-plane` to your tunnel network and point Cloudflare Tunnel to `http://alamia-cp-web:8000`.)*
7. Click **Deploy the stack**.

---

## 3B. Alternative: Direct CLI Build and Start on VPS

From `apps/control-plane`:

```bash
docker compose -f docker-compose.vps.yml build
docker compose -f docker-compose.vps.yml up -d
```

What starts automatically:
- **`postgres`** (`postgres:16-alpine`) with persistent `cp_pgdata` volume
- **`control-plane`** bound strictly to `127.0.0.1:8000:8000`:
  - Runs `php artisan migrate --force`
  - Syncs domain playbooks from `domains/` (`php artisan alamia:sync-playbooks`)
  - Optimizes config/routes/views (`php artisan optimize`)
- **`scheduler`** running `php artisan schedule:work` (executes `alamia:expire-stale-leases` every minute so abandoned `RESERVED` booking leases release quota automatically)

Verify health on the VPS:

```bash
curl -fsS http://127.0.0.1:8000/up
```

---

## 4. Seed Super Admin & First Agency (One-Time Setup)

Run inside the running `control-plane` container:

```bash
# Seed platform roles, Super Admin (admin@alamia.io), and demo/pilot tenant if desired
docker compose -f docker-compose.vps.yml exec control-plane php artisan db:seed

# Or provision a real agency tenant + initial route quota cleanly:
docker compose -f docker-compose.vps.yml exec control-plane php artisan alamia:provision-tenant kamal-express "KamalExpress" vfs-pk-jp 10 --owner-email=owner@kamalexpress.com
```

> Change seeded default passwords immediately after logging into `https://control.yourdomain.com/admin`.

---

## 5. Wire Cloudflare Tunnel (`cloudflared`)

### Option A — Host-installed `cloudflared` (Recommended)

In Cloudflare Zero Trust (`Networks -> Tunnels`) or `/etc/cloudflared/config.yml`, route the public hostname to loopback `http://127.0.0.1:8000`:

```yaml
ingress:
  - hostname: control.yourdomain.com
    service: http://127.0.0.1:8000
    originRequest:
      noTLSVerify: true
  - service: http_status:404
```

### Option B — Docker `cloudflared` sidecar

Set `CLOUDFLARE_TUNNEL_TOKEN=...` in `.env.vps` (or shell env) and run:

```bash
docker compose -f docker-compose.vps.yml --profile tunnel up -d
```

### Cloudflare Edge Recommendations for Laravel + Filament + API
- **SSL/TLS mode:** `Full` (or `Full (strict)` if terminating local TLS; `Full` works cleanly when tunnel connects to `http://127.0.0.1:8000`).
- **WAF / Bot Fight Mode:** Do **not** challenge `/api/v1/*` or `/api/webhooks/*` with interactive JS/CAPTCHA challenges — Operator Consoles (`POST /api/v1/workers/token`, `GET /api/v1/license/status`, `POST /api/v1/bookings/*`) and Gmail OTP webhooks (`POST /api/webhooks/otp/inbound`) are non-browser JSON clients. Add a Cloudflare WAF Skip rule for URI Path starts with `/api/`.
- **Origin verification:** Verify `https://control.yourdomain.com/up` returns HTTP `200`, and `https://control.yourdomain.com/login` loads over HTTPS without mixed-content warnings.

---

## 6. Point Local Staff Workstations (`start-operator-console.bat`) to VPS

On each staff PC inside `apps/execution-engine/.env`:

```ini
ALAMIA_CONTROL_PLANE_URL=https://control.yourdomain.com
ALAMIA_QUOTA_ENFORCEMENT=strict
# Leave ALAMIA_WORKER_API_TOKEN commented out so each staff member signs in with their Control Plane account.
```

Then run `start-operator-console.bat`. The local console (`http://127.0.0.1:8088`) continues using the staff member's local Chrome/network for VFS/GVC while authenticating, reserving/settling quota, polling OTPs, and honoring Force Logout / License Revocation against `https://control.yourdomain.com`.
