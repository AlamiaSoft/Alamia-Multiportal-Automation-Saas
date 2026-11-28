# Alamia Operator Console — End-to-End User Journeys (`P3.5`)

**Last Updated:** 2026-11-28  
**Scope:** Staff-facing local Operator Console (`http://127.0.0.1:8088`) covering **VFS Netherlands (`vfs-pk-nl`)** and **VFS Japan (`vfs-pk-jp`)** before `P4` Laravel Control Plane migration.  
**Automated Verification:** [`apps/execution-engine/tests/test_e2e_operator_journeys.py`](../../apps/execution-engine/tests/test_e2e_operator_journeys.py)

---

## Journey 1 — Client Roster Import & Persistent SQLite Queue
- **Actor:** Agency Staff (non-technical)
- **Preconditions:** Operator Console is open at `http://127.0.0.1:8088`.
- **Steps:**
  1. Staff clicks **Download Sample CSV** to get the exact column template (`alamia-clients-template.csv`).
  2. Staff selects and uploads their `.csv` (or `.json`) client roster via **1. Persistent Client Queue**.
  3. Staff refreshes the browser tab (or restarts the console the next morning).
  4. Staff re-uploads an updated CSV containing an already-booked client plus a new client.
- **Expected Outcomes:**
  - All valid clients appear in the table with status `QUEUED`, showing Route, VAC/Category, Passport, and Date Window.
  - Refreshing/restarting preserves every client row from SQLite (`operator_queue.db`).
  - Re-importing updates `QUEUED`/`FAILED` rows in place, inserts new clients, and **never overwrites** `BOOKED` or `AWAITING_PAYMENT` rows.

---

## Journey 2 — Client-Driven Deduplicated Poll Targets
- **Actor:** Agency Staff + Smart Poller
- **Preconditions:** 3 `QUEUED` clients imported (2 sharing `vfs-pk-jp / JPIA / JAPC`, 1 on `vfs-pk-nl / NKAR / Default_Netherlands_Pakistan`).
- **Steps:**
  1. Staff inspects **2. Client-Driven Smart Poller**.
  2. Staff marks the Netherlands client as `BOOKED`.
- **Expected Outcomes:**
  - Initially, **only 2** deduplicated targets appear (`VFS-PK-JP` with `2 queued`, `VFS-PK-NL` with `1 queued`) — never 3 separate API polls.
  - Once `VFS-PK-NL` has 0 `QUEUED` clients, it disappears from active poll targets and receives **0 poll requests**.

---

## Journey 3 — Single Sign-In & Live Session Reuse (Zero Repeated `/login`)
- **Actor:** Agency Staff + `LiveBrowserSession` (Chrome CDP `9222`)
- **Preconditions:** Chrome CDP `9222` auto-launched visibly on staff desktop.
- **Steps:**
  1. First run on `vfs-pk-jp` opens `/login`, pre-fills credentials, staff clears Turnstile & clicks Sign In.
  2. Console captures `auth_token` + live `clientsource`/`route` headers and keeps the tab open.
  3. Staff triggers a second check, a Smart Poller cycle, or **Book Selected Client** on `vfs-pk-jp`.
- **Expected Outcomes:**
  - Run #2+ logs **`Reused live session on vfs-pk-jp`** and executes directly inside the open tab via `PlaywrightFetchHttpClient` — **no new `/login` tab** and no VFS login throttling.

---

## Journey 4 — Slot Found -> Atomic Lock -> Stop Before Payment + Audible Alert
- **Actor:** Smart Poller + Agency Staff
- **Preconditions:** `QUEUED` client matches `(route_code, location_code, category_code, date_from..date_to)`; `Auto-Book & Stop at Payment` enabled.
- **Steps:**
  1. Staff clicks **Start Smart Poller**.
  2. Poller detects an available slot within the client's date window.
  3. Poller atomically locks the client (`QUEUED` -> `BOOKING`), runs `applicants` -> `fees` -> (OTP if required) -> `calendar` -> `timeslot` -> `schedule`, and halts at `STOPPED_BEFORE_PAYMENT`.
  4. Orange **Alert Banner** appears and Web Audio chime loops until staff clicks **Acknowledge & Silence**.
  5. Staff completes payment manually in Chrome and clicks **Mark Booked**.
- **Expected Outcomes:**
  - Client transitions cleanly: `QUEUED` -> `BOOKING` -> `AWAITING_PAYMENT` (with `RequestRefNo`) -> `BOOKED`.
  - No duplicate booking can occur for the same client even if another poll triggers concurrently.

---

## Journey 5 — Manual HITL OTP Resolution (Fallback for Japan / OTP Routes)
- **Actor:** Agency Staff + `CompositeOtpResolver`
- **Preconditions:** Route has `otp_policy.enabled = true` (e.g., `vfs-pk-jp`) and webhook OTP is unavailable/timed out.
- **Steps:**
  1. Worker requests OTP and pauses in `AWAITING OTP` state.
  2. Console displays the **MANUAL OTP REQUIRED** input panel and emits an `AWAITING_OTP` audible alert.
  3. Staff types the 6-digit OTP code and clicks **Submit OTP**.
- **Expected Outcomes:**
  - Worker immediately resumes with the submitted OTP code, completes scheduling up to `STOPPED_BEFORE_PAYMENT`, and hides the OTP panel.
  - On `vfs-pk-nl` (`otp_policy.enabled = false`), this step is skipped automatically.

---

## Journey 6 — Session Expiry (`401`) Isolation & Recovery
- **Actor:** Smart Poller + Agency Staff
- **Preconditions:** Smart Poller is monitoring both `vfs-pk-jp` and `vfs-pk-nl`.
- **Steps:**
  1. `vfs-pk-nl` returns `401` (`ACCOUNT_INVALID`), while `vfs-pk-jp` remains healthy.
  2. Staff re-authenticates `vfs-pk-nl` in Chrome and clicks **Resume Route**.
- **Expected Outcomes:**
  - Cached token for `vfs-pk-nl` is invalidated; **only `vfs-pk-nl`** enters `PAUSED_SESSION_EXPIRED` and emits a `SESSION_EXPIRED` alert.
  - `vfs-pk-jp` continues polling uninterrupted.
  - Clicking **Resume Route** restores `vfs-pk-nl` to `ACTIVE`.

---

## Journey 7 — Operator Diagnostics, Disk Logs & One-Click Copy
- **Actor:** Agency Staff
- **Steps:**
  1. Staff performs queue/poller actions in the Console.
  2. Staff clicks **Copy Logs** in **5. Activity Log**.
- **Expected Outcomes:**
  - Activity Log displays timestamped events in real time, **Copy Logs** confirms `Copied!`, and identical entries are persisted on disk in `apps/execution-engine/data/operator-console.log`.
