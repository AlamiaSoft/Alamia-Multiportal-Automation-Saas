# OTP Ingestion Architecture & Strategy

**Status:** Active (`P4-Lite` Laravel 13 Control Plane Webhook + B2B/B2C Scale Spec)  
**Last Updated:** 2026-12-01

---

## 1. Architectural Principle

OTP retrieval is modeled in `apps/execution-engine` as a **pluggable, consent-gated `OtpProvider` pipeline** (`CompositeOtpResolver`). Automated OTP ingestion never bypasses MFA — it retrieves the legitimate verification code delivered to an operator-owned/authorized channel and submits it to the portal's official OTP verification endpoint.

All automated OTP ingestion routes through one unified Control Plane webhook (`POST /api/v1/webhooks/otp/inbound`) supporting both **`channel: "email"`** (now) and **`channel: "sms"`** (Android SMS Gateway later).

---

## 2. Verified VFS Global Email Observations (2026-12-01)

From live VFS Global OTP emails (Japan & Austria):
1. **Gmail `+` sub-addressing is NOT supported by VFS Global** — `+alias` cannot be used to register multiple VFS accounts on one free Gmail. Parallel bookings require **N distinct email addresses**.
2. **Exact Country Portal URL is embedded in every VFS OTP email** along with an exact **3-minute (`180s`) expiry**:
   - Austria: `The OTP for your application with VFS Global is <6-digits>. The OTP will expire in 3 mins. ... Website: https://visa.vfsglobal.com/pak/en/aut/` → maps 1:1 to `route_header = pak/en/aut` (`vfs-pk-at`).
   - Japan: `The OTP for your application with VFS Global is <6-digits>. The OTP will expire in 3 mins. ... Website: https://visa.vfsglobal.com/pak/en/jpn/` → maps 1:1 to `route_header = pak/en/jpn` (`vfs-pk-jp`).
3. **2+ Hour Email OTP Block Risk:** Firing rapid/repeated OTP requests on the same email address can trigger a **2+ hour VFS email block**.

---

## 3. Correlation & Anti-Block Architecture (4 Layers)

1. **Deterministic Portal URL + Recipient Routing:** `POST /api/v1/webhooks/otp/inbound` parses the 6-digit OTP and `https?://visa\.vfsglobal\.com/([a-z]{3}/[a-z]{2}/[a-z]{3})` → resolves `detected_route_code` via `route_header` and sets `expires_at = received_at + 180s`. Even if one email is registered on multiple countries, Japan and Austria OTPs never mix.
2. **N Distinct Portal Accounts (Zero Contention):** Parallel bookings use separate Gmail accounts (Phase A) or catch-all domain addresses (Phase C), running 100% concurrently.
3. **Per-Mailbox Lock & Cooldown Pacing (`otp_channel_locks`):** Before clicking **Generate OTP**, workers call `POST /api/v1/otp/acquire-slot` enforcing:
   - Mutual exclusion on `(tenant_id, normalized_recipient, route_code)` during the Generate→Consume window (~60s TTL).
   - Configurable **per-email anti-throttle cooldown** (`min_email_cooldown_seconds`) so rapid consecutive OTP triggers on the same email are paced or automatically shifted to another healthy account in the N-account pool.
4. **Quarantine & Manual HITL Safety Net:** If VFS throttles an email (`COOLDOWN_OTP_BLOCK`, 2.5h quarantine), `AccountPoolStore` rotates to the next healthy booker account; if automated OTP times out, `ManualHitlOtpProvider` chimes and prompts the operator in the Console.

---

## 4. Ingestion Strategy by Scale Phase

| Phase | Email Source | Transport to Laravel Webhook | Latency | Notes |
| :--- | :--- | :--- | :---: | :--- |
| **Phase A — Pilot (KamalExpress, N Free Gmails)** | Free Gmail accounts (`jp1@gmail.com`, …) | **Primary:** Gmail Filter (`from:vfsglobal.com`) → **Cloudflare Email Routing Worker** → `POST /api/v1/webhooks/otp/inbound` (zero passwords stored)<br>**Fallback:** Optional Python **IMAP-to-Webhook bridge** (`tools/scripts/imap_otp_bridge.py` via Gmail App Passwords) | **1–3s** | **Avoid Chrome Extensions watching Gmail tabs** (background tab sleep & fragile DOM). Always retain **Manual HITL OTP** fallback. |
| **Phase B — Multi-Agency VPS** | Agency Gmail filters OR dedicated domain | Cloudflare Email Worker → Laravel Webhook | **1–2s** | Same webhook contract; add Android SMS Gateway (`channel: "sms"`) for SMS-OTP portals & 3DS bank OTPs. |
| **Phase C — Commercial B2B + B2C Launch (`100s–1,000s` Clients)** | **Catch-All Custom Domain(s)** (e.g., `*@b.alamiamail.com` or agency subdomain) | **Cloudflare Email Routing Catch-All** → Email Worker → Laravel Webhook + **Redis / Laravel Reverb Push** | **< 1s** | **Mandatory for scale:** Free Gmails cannot scale to 1,000s of clients. Catch-all domains give every Booker account (`jp-001@...` .. `jp-500@...`) a unique mailbox with zero manual forwarding rules, 100% parallel OTP delivery, and zero 2-hour email-block pileups. |

---

## 5. Security & Consent Invariants

- Automated OTP retrieval requires explicit account-level consent (`account_ref.otp_auto_retrieval_consented == true`).
- OTP codes are **encrypted at rest** in `otp_messages` (`otp_code_encrypted`), expire automatically (`180s` for VFS), are **single-use** (`consumed_at` set atomically on read), and are **never logged in plaintext** in `EventLog`, `WorkerLog`, or `DiscoveryPackage`.
- Sender allowlists (`otp_policy.sender_allowlist`, e.g., `["vfsglobal.com"]`) and `received_at >= requested_at - 2s` prevent stale or unrelated emails from being consumed.
