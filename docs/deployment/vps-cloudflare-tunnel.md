# Alamia Control Plane — VPS + Portainer + Cloudflare Tunnel Deployment Guide

This guide follows [alamia-vps-deployment](file:///f:/Playgrounds/Alamia-Multiportal-Automation-Saas/.agents/skills/alamia-vps-deployment/SKILL.md) to deploy the **Alamia Control Plane** (`apps/control-plane`) on the Alamia VPS using **Portainer Stacks**, the shared **`alamia-network`**, **`webdevops/php-nginx:8.3-alpine`**, and **Cloudflare Tunnel (`cloudflared`)**.

---

## 1. Prerequisites on the VPS

- Docker + Portainer running
- Shared bridge network created once on the VPS:
  ```bash
  docker network create alamia-network
  ```
- Cloudflare Zero Trust Tunnel (`cloudflared`) running on the VPS

---

## 2. Deploy via Portainer Stack (GitHub Repository)

In **Portainer -> Stacks -> Add stack**:

1. **Name:** `alamia-control-plane`
2. **Build method:** **Repository**
3. **Repository URL:** `https://github.com/AlamiaSoft/Alamia-Multiportal-Automation-Saas`
4. **Reference:** `refs/heads/main`
5. **Compose path:** `portainer-stack.yml`
6. **Environment variables** (**Advanced mode** — `APP_KEY` is optional; if omitted it is auto-generated and persisted inside `cp_storage`):
   ```ini
   APP_URL=https://control.yourdomain.com
   CONTROL_PLANE_PORT=8008
   DB_HOST=alamia-cp-postgres
   DB_DATABASE=alamia_control_plane
   DB_USERNAME=alamia
   DB_PASSWORD=REPLACE_WITH_STRONG_PG_PASSWORD
   ALAMIA_MCP_ADMIN_TOKEN=REPLACE_WITH_STRONG_MCP_TOKEN
   ALAMIA_OTP_WEBHOOK_SECRET=REPLACE_WITH_STRONG_OTP_SECRET
   ```
7. Click **Deploy the stack**.

---

## 3. Seed Super Admin & First Agency (One-Time Setup)

Open the `control-plane` container console in Portainer (or run on the VPS):

```bash
php artisan db:seed
# Or provision a real agency tenant + initial route quota:
php artisan alamia:provision-tenant kamal-express "KamalExpress" vfs-pk-jp 10 --owner-email=owner@kamalexpress.com
```

> Change seeded default passwords immediately after logging into `https://control.yourdomain.com/admin`.

---

## 4. Wire Cloudflare Tunnel (`cloudflared`)

In **Cloudflare Zero Trust -> Networks -> Tunnels -> Public Hostname**:
- **Hostname:** `control.yourdomain.com`
- **Service Type:** `HTTP`
- **URL:** `http://localhost:8008` (matches `CONTROL_PLANE_PORT`, bound strictly to `127.0.0.1`)

### Cloudflare Edge Recommendations
- **SSL/TLS mode:** `Full`
- **WAF / Bot Fight Mode:** Add a WAF Skip rule for URI Path starts with `/api/` so Operator Consoles (`/api/v1/*`) and Gmail OTP webhooks (`/api/webhooks/*`) are never challenged with interactive JS/CAPTCHA.

---

## 5. Point Local Staff Workstations (`start-operator-console.bat`) to VPS

On each staff PC inside `apps/execution-engine/.env`:

```ini
ALAMIA_CONTROL_PLANE_URL=https://control.yourdomain.com
ALAMIA_QUOTA_ENFORCEMENT=strict
# Leave ALAMIA_WORKER_API_TOKEN commented out so staff sign in with their Control Plane account.
```

Then run `start-operator-console.bat`.
