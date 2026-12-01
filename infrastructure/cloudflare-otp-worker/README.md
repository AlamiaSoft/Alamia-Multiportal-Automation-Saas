# Cloudflare Email Routing OTP Worker

Forwards VFS Global OTP emails to the Alamia Control Plane (`POST /api/v1/webhooks/otp/inbound`) in **1–3 seconds** with **zero Gmail passwords stored**.

## Phase A Setup (Free Gmail Accounts)
1. In Cloudflare Dashboard for your domain (e.g., `alamiaconnect.com`), enable **Email Routing**.
2. Create an Email Worker using [`worker.js`](./worker.js) and set secrets:
   - `ALAMIA_WEBHOOK_URL` = `https://<your-control-plane>/api/v1/webhooks/otp/inbound`
   - `ALAMIA_WEBHOOK_SECRET` = matches `ALAMIA_OTP_WEBHOOK_SECRET` in `apps/control-plane/.env`
   - `ALAMIA_TENANT_ID` = `kamal-express`
3. Route `otp@alamiaconnect.com` → this Email Worker.
4. In each free Gmail account registered on VFS Global (takes 60 seconds once):
   - **Settings → Forwarding and POP/IMAP → Add a forwarding address** (`otp@alamiaconnect.com`).
   - **Filters → Create filter:** `from:(vfsglobal.com) OR subject:(OTP)` → **Forward to `otp@alamiaconnect.com`**.

## Phase C Scale Setup (1,000+ Clients — Catch-All Custom Domain)
Point Cloudflare **Catch-All** on a dedicated booking domain (e.g., `*@b.alamiamail.com`) directly to this exact same Worker. Every Booker account (`jp-001@b.alamiamail.com`, `jp-002@...`) works immediately with zero manual Gmail filters.
