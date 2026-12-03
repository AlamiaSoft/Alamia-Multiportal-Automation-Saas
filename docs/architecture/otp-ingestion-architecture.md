# OTP Ingestion Architecture & Strategy

**Status:** Active (`P4-Lite` Laravel 13 Control Plane + Live Cloudflare Email Routing Worker Verified 2026-12-03)  
**Last Updated:** 2026-12-03

---

## 1. Architectural Principle

OTP retrieval is modeled in `apps/execution-engine` as a **pluggable, consent-gated `OtpProvider` pipeline** (`CompositeOtpResolver`). Automated OTP ingestion never bypasses MFA — it retrieves the legitimate verification code delivered to an operator-owned/authorized channel and submits it to the portal's official OTP verification endpoint.

All automated OTP ingestion routes through one unified Control Plane webhook (`POST /api/v1/webhooks/otp/inbound`) supporting both **`channel: "email"`** (live today) and **`channel: "sms"`** (Android SMS Gateway in Phase B/C).

---

## 2. Verified VFS Global Email Observations

From live VFS Global OTP emails ([`email-format/otp-email.txt`](../../email-format/otp-email.txt)):
1. **Actual Sender Domain is `@vfshelpline.com` (not `@vfsglobal.com`):**
   - Header: `From: VFS Global <donotreply@vfshelpline.com>` (`Email: info@vfshelpline.com`)
   - Subject: `One Time Password`
   - Body: `The OTP for your application with VFS Global is 433056. The OTP will expire in 3 mins. ... Website: https://visa.vfsglobal.com/pak/en/jpn/`
   - *Operational Impact:* Gmail filters must match `@vfsglobal` (or `@vfshelpline OR @vfsglobal`), **not** `from:vfsglobal.com` alone.
2. **Gmail `+` sub-addressing is NOT supported by VFS Global** — `+alias` cannot be used to register multiple VFS accounts on one free Gmail. Parallel bookings require **N distinct email addresses**.
3. **Exact Country Portal URL is embedded in every VFS OTP email** along with an exact **3-minute (`180s`) expiry**:
   - Austria: `Website: https://visa.vfsglobal.com/pak/en/aut/` → `route_header = pak/en/aut` (`vfs-pk-at`)
   - Japan: `Website: https://visa.vfsglobal.com/pak/en/jpn/` → `route_header = pak/en/jpn` (`vfs-pk-jp`)
4. **2+ Hour Email OTP Block Risk:** Firing rapid/repeated OTP requests on the same email address can trigger a **2+ hour VFS email block**.

---

## 3. Correlation & Anti-Block Architecture (4 Layers)

1. **Deterministic Portal URL + Recipient Routing:** `POST /api/v1/webhooks/otp/inbound` parses the 6-digit OTP and `https?://visa\.vfsglobal\.com/([a-z]{3}/[a-z]{2}/[a-z]{3})` → resolves `detected_route_code` via `route_header` and sets `expires_at = received_at + 180s`. Even if one email is registered on multiple countries, Japan and Austria OTPs never mix.
2. **N Distinct Portal Accounts (Zero Contention):** Parallel bookings use separate Gmail accounts (Phase A) or catch-all domain addresses (Phase C), running 100% concurrently.
3. **Per-Mailbox Lock & Cooldown Pacing (`otp_channel_locks`):** Before clicking **Generate OTP**, workers call `POST /api/v1/otp/acquire-slot` enforcing:
   - Mutual exclusion on `(tenant_id, normalized_recipient, route_code)` during the Generate→Consume window (~60s TTL).
   - Configurable **per-email anti-throttle cooldown** (`min_email_cooldown_seconds`) so rapid consecutive OTP triggers on the same email are paced or automatically shifted to another healthy account in the N-account pool.
4. **Quarantine & Manual HITL Safety Net:** If VFS throttles an email (`COOLDOWN_OTP_BLOCK`, 2.5h quarantine), `AccountPoolStore` rotates to the next healthy booker account; if automated OTP times out, `ManualHitlOtpProvider` chimes and prompts the operator in the Console.

---

## 4. Phase A Implementation (Live & Verified — 2026-12-03)

Phase A connects KamalExpress's existing Gmail account (`kamalexpress094@gmail.com`) to the Hetzner VPS Control Plane (`https://automate.alamiaconnect.com`) without storing any Gmail passwords or running extra Python IMAP bridges.

### Step-by-Step Setup Executed
1. **Local Wrangler Toolchain ([`infrastructure/cloudflare-otp-worker/package.json`](../../infrastructure/cloudflare-otp-worker/package.json)):**
   - Installed `wrangler` locally as a dev dependency (`node_modules/` gitignored) and authenticated via `npx wrangler login`.
2. **Intelligent Cloudflare Worker ([`infrastructure/cloudflare-otp-worker/worker.js`](../../infrastructure/cloudflare-otp-worker/worker.js)):**
   - Configured `wrangler.toml` for `alamia-otp-forwarder` (`https://alamia-otp-forwarder.amr-shah.workers.dev`) with `[observability.logs]` (`enabled = true`, `invocation_logs = true`, `persist = true`), `ALAMIA_WEBHOOK_URL = "https://automate.alamiaconnect.com/api/v1/webhooks/otp/inbound"`, `ALAMIA_TENANT_ID = "kamal-express"`, and `ALLOWED_PORTAL_DOMAINS = "vfshelpline.com,vfsglobal.com,gvcworld.eu"`.
   - Uploaded `ALAMIA_WEBHOOK_SECRET` via `npm run secret` matching `ALAMIA_OTP_WEBHOOK_SECRET` in Portainer.
   - Added a `fetch()` health handler (`{"ok":true,"worker":"alamia-otp-forwarder","mode":"email-routing"}`) so browser/probe visits do not log uncaught handler exceptions.
   - Added format-aware filtering (`One Time Password` / `OTP for your application` + 6-digit OTP extraction + portal domain check) so non-OTP emails are ignored rather than hitting Laravel, and Gmail forwarding verification emails (`forwarding-noreply@google.com`) log their `mail.google.com/mail/vf-...` link directly to `npm run tail`.
3. **Subdomain Email Routing (`otp.kamalexpress.com.pk`):**
   - Root `kamalexpress.com.pk` already had active business MX records (`code: 2008` in Cloudflare), so Email Routing was enabled strictly on subdomain **`otp.kamalexpress.com.pk`** (zero impact on company email).
   - Added routing rule: `vfs@otp.kamalexpress.com.pk` → **Send to a Worker** → `alamia-otp-forwarder`.
4. **Gmail Forwarding & Filter (1-Time per VFS Mailbox):**
   - Added forwarding address `vfs@otp.kamalexpress.com.pk` in `kamalexpress094@gmail.com` (**Settings → Forwarding and POP/IMAP**).
   - Captured the verification link in `npm run tail`, opened it in the Chrome profile signed into `kamalexpress094@gmail.com` to confirm, and kept **"Disable forwarding"** selected globally so personal mail stays in Gmail.
   - Created a Gmail filter matching `@vfsglobal` (and `"One Time Password"`) → **Forward it to:** `vfs@otp.kamalexpress.com.pk`.
   - Account activation emails, booking confirmations, and receipts sent to `kamalexpress094@gmail.com` stay directly in Gmail's Inbox.
5. **Live Verification Result (2026-12-03):**
   - `VFSUiBooker` reached OTP Gate (`[11:47:41]`), automatically retrieved and verified the live OTP (`[11:47:51]`, **10s total latency**), selected `2026-12-04` (`STRadio1`), and parked Chrome on Payment Checkpoint (`STOPPED_BEFORE_PAYMENT`, Ref `1051372844`).

### Role Separation in Phase A
- **Platform Admin / DevOps (once):** Deploy Worker, set `ALAMIA_WEBHOOK_SECRET`, configure `otp.<domain>` DNS + routing rule.
- **Agency Owner / IT (once per VFS Gmail):** Confirm forwarding address + create Gmail filter.
- **Booking Staff (N operators):** **Zero CLI/DNS/Cloudflare setup** — staff only sign into `start-operator-console.bat` and execute bookings.

---

## 5. Planned Scale Architecture (Phase B & Phase C)

| Phase | Email / OTP Source | Non-OTP Mail (Activations, Confirmations, Receipts) | Transport & Latency | Target Scale |
| :--- | :--- | :--- | :--- | :--- |
| **Phase A — Pilot (Live)** | Agency Gmail(s) (`kamalexpress094@gmail.com`, …) + Gmail filter (`@vfsglobal`, `"One Time Password"`) | Remains in the Gmail Inbox directly | Cloudflare Email Routing (`vfs@otp.kamalexpress.com.pk`) → Worker → Webhook (**~1–10s**) | 1–10 mailboxes / 1–5 staff |
| **Phase B — Multi-Agency VPS** | Per-agency subdomains (`*@otp.<agency-domain>`) or managed agency mailboxes + Android SMS Gateway (`channel: "sms"`) | Worker forwards non-OTP emails via Cloudflare `message.forward(env.FALLBACK_FORWARD_EMAIL)` | Cloudflare Catch-All → Worker → Webhook (**1–2s**) + SMS Gateway for 3DS / SMS portals | 10–100 accounts / multiple agencies |
| **Phase C — Commercial B2B + B2C Cloud** | **Catch-All Custom Domain(s)** (`*@b.alamiamail.com` or `*@otp.<agency-domain>`) | Worker forwards non-OTP emails to each tenant's verified desk inbox (`FALLBACK_FORWARD_EMAIL` / per-tenant routing map) | Cloudflare Catch-All → Worker → Webhook + **Redis / Laravel Reverb Push** (**< 1s**) | 100s–1,000s concurrent clients |

### How Phase B / C Eliminates Manual Gmail Setup Completely
1. **Single Cloudflare Catch-All Rule:** Route `*@otp.<domain>` (or `*@b.alamiamail.com`) → `alamia-otp-forwarder`.
2. **Direct Portal Account Addresses:** Register accounts directly as `jp-001@otp.<domain>`, `jp-002@otp.<domain>`, `at-001@otp.<domain>`, etc.
   - VFS sends OTPs directly to Cloudflare MX → Worker → Laravel (`recipient = jp-001@otp.<domain>`).
   - **Zero** Gmail accounts, **zero** `wrangler tail` confirmation links, and **zero** Gmail filters.
3. **Handling Account Activations, Booking Confirmations & Receipts Without Third-Party SMTP:**
   - **Planned Worker Enhancement (`worker.js`):** When an email arriving on Catch-All is **not** a login OTP (e.g., VFS account activation email, password reset, appointment PDF, payment receipt), `worker.js` calls Cloudflare's built-in `await message.forward(targetInbox)` (no SendGrid, Mailgun, SES, or SMTP signup needed).
   - **Important:** `FALLBACK_FORWARD_EMAIL` forwarding in `worker.js` is **not yet implemented in Phase A** (while accounts are still on Gmail, confirmations already stay in Gmail). It will be added before enabling Catch-All portal registration in Phase B/C.
   - **Applicant Confirmations:** During bookings, the Applicant Details form continues using the applicant's or agency desk's email so official appointment letters also go directly there.
4. **Multi-Tenant Webhook Routing:** In Phase B/C, remove fixed `ALAMIA_TENANT_ID` from `wrangler.toml` (or map `recipient` domain/prefix in Laravel `AccountPool` / `Tenant`) so one shared Cloudflare Worker serves all agencies cleanly.

---

## 6. Assumptions, Risks & Mitigations

| # | Assumption / Constraint | Risk if Violated | Mitigation / Fallback |
| :---: | :--- | :--- | :--- |
| 1 | **Target portal accepts custom domain emails** (`@otp.kamalexpress.com.pk`, `@b.alamiamail.com`) | Some portals block non-consumer domains during registration | Keep `imap_otp_bridge.py` (`tools/scripts/imap_otp_bridge.py`) or 1-time admin Gmail forwarder for portals requiring `@gmail.com`; test custom-domain registration on VFS before bulk migration |
| 2 | **Cloudflare `message.forward()` destination is pre-verified** | Cloudflare rejects `message.forward()` to unverified email addresses | Register every tenant fallback destination under **Cloudflare Dashboard → Email → Email Routing → Destination addresses** during agency onboarding |
| 3 | **Gmail filters do not run on Spam** | If VFS OTP email lands in Gmail Spam, Phase A forwarding silently skips it | Whitelist `donotreply@vfshelpline.com` / `@vfsglobal.com` ("Never send it to Spam" in Gmail filter) + keep Manual HITL OTP fallback |
| 4 | **Cloudflare WAF does not JS-challenge `/api/v1/*`** | Bot Fight Mode / WAF challenges block Worker `POST /api/v1/webhooks/otp/inbound` and Operator Console APIs | Add Cloudflare WAF Skip rule for `URI Path starts with /api/` on `automate.alamiaconnect.com` |
| 5 | **`ALAMIA_WEBHOOK_SECRET` matches `ALAMIA_OTP_WEBHOOK_SECRET`** | Worker receives `401 INVALID_WEBHOOK_SECRET` | Sync secrets on rotation (`npm run secret` in `infrastructure/cloudflare-otp-worker` + Portainer env) |

---

## 7. Security & Consent Invariants

- Automated OTP retrieval requires explicit account-level consent (`account_ref.otp_auto_retrieval_consented == true`).
- OTP codes are **encrypted at rest** in `otp_messages` (`otp_code_encrypted`), expire automatically (`180s` for VFS), are **single-use** (`consumed_at` set atomically on read), and are **never logged in plaintext** in `EventLog`, `WorkerLog`, or `DiscoveryPackage`.
- Sender allowlists (`otp_policy.sender_allowlist`, e.g., `["vfshelpline.com", "vfsglobal.com"]`) and `received_at >= requested_at - 2s` prevent stale or unrelated emails from being consumed.
