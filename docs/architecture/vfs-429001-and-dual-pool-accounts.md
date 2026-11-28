# VFS Global `429001` Protection & Dual-Pool Multi-Account Architecture

**Applies To:** Local Operator Console (`P3.5`) & Laravel 13 Control Plane (`P4`)  
**Last Updated:** 2026-11-28

---

## 1. What `429001 (Access Restricted for User ID)` Is
`429001` is VFS Global's **per-User-ID behavioral/velocity lock** (distinct from IP-only blocks or Cloudflare `403`). It is triggered by:
1. **High login velocity on one User ID** (e.g. >3–5 `/user/login` calls within 1–2 hours, or restarting a worker without reusing the live `sessionStorage` JWT).
2. **Aggressive single-account polling** (polling faster than ~2–3 minutes on one account).
3. **Repeated incomplete booking / OTP attempts** (hitting `/appointment/applicants`, `Generate OTP`, `Regenerate OTP`, or wrong OTPs without completing checkout).
4. **Reusing one VFS email across multiple countries** (e.g., Japan + Netherlands + Austria on the same email).

### Immediate Operator SOP When `429001` Fires
- **Do NOT keep trying to log in** on the restricted User ID — repeated attempts extend the lock.
- Wait **2 to 24 hours** (automatic cooldown on first strike). The worker automatically quarantines that account for **24 hours (`COOLDOWN_429001`)** and fails over to the next healthy account in the pool.

---

## 2. Dual-Pool Multi-Account Architecture (`MONITOR` vs. `BOOKER`)

| Pool Role | Purpose | Operational Rule |
| :--- | :--- | :--- |
| **`MONITOR`** | Continuous `CheckIsSlotAvailable` slot polling | Conservative pacing (**180–360s** jitter per account). Rotate 2–3 `MONITOR` accounts per country to achieve ~60–90s effective coverage without stressing any single User ID. |
| **`BOOKER`** | Executing `VFSUiBooker` (`Start New Booking` -> Payment) | Kept completely clean — **zero polling**. Only touched when a real slot is confirmed open, ensuring minimal velocity score during applicant save and OTP verification. |

### Tenant Account Naming Best Practice (Agency Side)
Agencies (e.g., KamalExpress) should provision separate VFS accounts per country and role:
- `staff1_jp_mon@agency.com`, `staff2_jp_mon@agency.com`, `staff1_jp_book@agency.com`
- `staff1_nl_mon@agency.com`, `staff1_nl_book@agency.com`

Our Operator Console warns if the exact same `username` is registered across two different routes.

---

## 3. Zero-Login `sessionStorage` Recovery
To prevent unnecessary `/user/login` calls whenever the local Operator Console restarts:
- Before opening `/login`, `LiveBrowserSession` checks open Chrome CDP tabs matching `context.base_url`.
- If a tab is already past `/login` (e.g., `/dashboard`), it reads the live JWT directly from Chrome's `sessionStorage` and reuses the session with **zero new login calls**.

---

## 4. 1:1 Promotion Path (`P3.5` SQLite -> `P4` Laravel 13 PostgreSQL)
The local SQLite `portal_accounts` schema (`id`, `label`, `route_code`, `role`, `username`, `password_enc`, `proxy_string`, `status`, `cooldown_until`, `last_used_at`, `last_login_at`, `login_count_24h`, `last_error`) maps 1:1 to the future Laravel 13 `PortalAccount` Eloquent model (adding `tenant_id` and `proxy_id`), with passwords encrypted at rest (`Fernet` locally; Laravel `encrypted` cast / KMS in `P4`).
