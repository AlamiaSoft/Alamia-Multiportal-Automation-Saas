# OTP Ingestion Architecture & Strategy

**Status:** Approved for KamalExpress Handover (VFS Japan & Netherlands)  
**Last Updated:** 2026-11-27

---

## 1. Architectural Principle

OTP retrieval is modeled in `apps/execution-engine` as a **pluggable, consent-gated `OtpProvider` pipeline** (`CompositeOtpResolver`). Automated OTP ingestion never bypasses MFA — it retrieves the legitimate verification code delivered to an operator-owned/authorized channel and submits it to the portal's official OTP verification endpoint.

---

## 2. Evaluation of Email OTP Ingestion Approaches

| Approach | Latency | Agency Friction | Credential / Auth Risk | Status / Decision |
| :--- | :---: | :--- | :--- | :--- |
| **1. Gmail Filter → Existing OTP Webhook** (`keportal.alamiaconnect.com/api/otp/webhook`) | **1–3s (Push)** | **Low** — 1-time Gmail filter (`from:vfsglobal.com`) forwarding to webhook ingestion | **Lowest** — Alamia never stores Gmail passwords or OAuth tokens | **PRIMARY (Active Now)** — extend existing webhook deployment for email OTPs; execution engine fetches via `WebhookOtpProvider` |
| **2. Manual HITL Fallback** (`ManualHitlOtpProvider`) | Human speed | Manual entry | None | **REQUIRED FALLBACK (Always Active)** — essential when staff prefer not to configure email forwarding or automated retrieval times out |
| **3. Direct IMAP TLS** (`AuthorizedEmailOtpProvider`) | 3–5s (Poll) / 1s (IDLE) | **Medium** — requires Gmail App Password (2FA) per mailbox | **Medium** — requires storing encrypted app passwords; new VPS IPs may trigger provider prompts | **LOW-PRIORITY FUTURE ADDITION** — core provider already implemented & tested in `otp_provider.py`, deferred for production rollout |
| **4. Dedicated Inbound Email-to-Webhook** *(Cloudflare Email Workers / Mailgun / SES)* | < 1s (Push) | **Zero** (dedicated alias domain like `otp.alamiaconnect.com`) | **Lowest** | **DEFERRED (Not Needed Now)** — existing external OTP webhook covers current need; revisit if scaling to dozens of independent tenants |
| **5. Gmail API / MS Graph OAuth Push** | 1–2s (Push) | Low for user, high compliance cost (Google CASA audit for `gmail.readonly`) | Low | **DEFERRED (Enterprise SaaS Scale)** |

---

## 3. Approved Retrieval Priority Order (KamalExpress)

```text
1. WebhookOtpProvider  ──►  Polls / fetches from existing OTP webhook service
        │                   (unified SMS Gateway + Gmail-forwarded Email OTPs)
        ▼ (on timeout or unconfigured)
2. ManualHitlOtpProvider ──► Escalates to operator via UI / Push notification
        │
   [Low-Priority Future Option: AuthorizedEmailOtpProvider (IMAP TLS)]
```

## 4. Security & Consent Invariants
- Automated email OTP retrieval requires explicit account-level consent (`account_ref.otp_auto_retrieval_consented == true` in `ExecutionTask`).
- Sender allowlists (`otp_policy.sender_allowlist`, e.g., `["vfsglobal.com"]`) and strict timestamp windows prevent stale or unrelated emails from being parsed.
- OTP codes are kept in memory only and never logged in plaintext (`EventLog`, `WorkerLog`, or `DiscoveryPackage`).
