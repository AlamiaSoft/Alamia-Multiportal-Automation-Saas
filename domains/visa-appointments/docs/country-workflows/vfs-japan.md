# Country Playbook — VFS Global Japan (`vfs-pk-jp`)

- **Rollout Status:** `LIVE` — **Islamabad (`JPIA`) Primary** (Karachi `JAPB` expansion in progress)
- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/jpn`
- **Route Config:** [`domains/visa-appointments/routes/vfs-japan/route.json`](../../routes/vfs-japan/route.json)
- **Pass-Through VFS Service Fee:** PKR 3,500 (~USD \$12.50, paid online at booking via PXP; official Japan visa fee is PKR 0 for Pakistani nationals).

---

## 1. Operator Quick-Start (Agency Daily Runbook)

1. **Verify Quota:** Open the Operator Console (`http://127.0.0.1:8088`) and check the green **Quota Badge** in the top header (`JP: X/Y remaining`). You can queue active Japan clients up to your remaining quota; quota is **deducted only after payment succeeds (`Mark Booked`)**.
2. **Add N Dedicated Japan Accounts (Account Pool):**
   - Add **separate free Gmail accounts** for `vfs-pk-jp` (recommended: at least 1 `MONITOR` + 2 or more `BOOKER` accounts).
   - **Important VFS Rules:**
     - Do **not** use Gmail `+` aliases (VFS Global rejects `+` addressing).
     - Avoid hammering the same Gmail with rapid OTP requests — VFS can block an email for **2+ hours**. Each pooled account runs in its **own isolated Chrome profile (`CDP :9223+`)** so sessions never collide and the engine rotates automatically on `429001` or `COOLDOWN_OTP_BLOCK`.
3. **Queue Clients:** Add applicants in the Console UI or upload the **Japan CSV Template** using the exact codes in Section 2 below. Check the path badge (`E2E_VERIFIED` / `WORKFLOW_CAPTURED` = ready for auto-booking; other paths = monitor only until verified).
4. **Morning Sign-In:** Click **Check Slots** or start **Smart Poller** → Chrome opens visibly for that account → solve Turnstile & click **Sign In** once. Leave Chrome open so the live session is reused all day.
5. **OTP Verification (`email_otp` — 3-Minute Expiry):**
   - VFS sends the 6-digit OTP to the **logged-in VFS account's Gmail** with `Website: https://visa.vfsglobal.com/pak/en/jpn/` and a **3-minute validity**.
   - **Auto-OTP:** If your Gmail filter (`from:vfsglobal.com`) forwards to Alamia's Control Plane OTP webhook (or IMAP bridge is running), the code is matched automatically by `(email, pak/en/jpn)`.
   - **Manual Fallback:** If auto-OTP doesn't arrive in time, the Console chimes (`AWAITING OTP`) — check the logged-in account's Gmail (including Spam) and enter the 6-digit code in the Console. Use **Regenerate OTP** only after the 30s cooldown.
6. **Complete Payment & Close Out:**
   - The engine automatically fills applicant details, waits out VFS countdown timers (~31s Step-1, ~29s Step-2), picks the earliest Standard (`STRadio*`) slot, skips paid add-ons (`/services`), accepts Terms, and **stops strictly on `PG-Component/Payment/PXP`** with an orange alert + audible alarm.
   - Click **Acknowledge & Silence**, complete payment in Chrome within VFS's ~10–15 min window, and click **Mark Booked** in the Console to settle the booking reference (`RequestRefNo`).

---

## 2. Visa Centers, Categories & Sub-Categories (`catalog`)
- **Centers:**
  - `JPIA` — Japan Visa Application Center, Islamabad *(Primary Launch Center)*
  - `JAPB` — Japan Visa Application Centre, Karachi *(Bonus Expansion)*
- **Appointment Categories & Sub-Categories (Exact Verbatim VFS Labels — Verified via Discovery Studio `sess_1795867349469`):**
  - **`Long stay`** (API category code `JAPD` on `JPIA` Islamabad; `LSSS` on `JAPB` Karachi):
    - `Long Term Stay with Certificate of Eligibility`
  - **`Short Stay`** (`SHORT_STAY`):
    - `Short Stay - Business`
    - `Short Stay - Tourism`
    - `Short Stay - Visiting Family and Friends`
  - *(Worker strictly enforces the client's `category_code` and `sub_category_code` and refuses to guess defaults.)*

---

## 3. Exact Live-Verified Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/dashboard`.
2. **`select_appointment_details` (`/application-detail`):** Strictly select client's `location_code` (Center), `category_code` (`Long stay` vs `Short Stay`), and `sub_category_code`. Dynamically watch for either **Continue** enabling (`Earliest available slot...`), VFS's *"no appointment slots are currently available"* banner, or a dynamic Step-1 `"Please wait N seconds"` countdown timer (observed `31s` on Long Stay).
3. **`fill_and_save_applicants`:** Fill all 10 fields on `/your-details` (`DD/MM/YYYY` dates, exact `^Male$`/`^Female$` match, `#dateOfBirth`, `#passportExpirtyDate`, `placeholder="44"`, `placeholder="012345648382"`). Dynamically parse VFS's `"Please wait N seconds before saving"` warning (~20–30s), wait `N + 2` seconds, and retry **Save** until **Your Details Summary** renders (up to 12s). Repeat via **Add another applicant** for multi-applicant bookings.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. **`verify_otp`:**
   - **Channel:** `email_otp` (sent to `portal_account_email` with `Website: https://visa.vfsglobal.com/pak/en/jpn/`, valid for **3 mins**).
   - Clicks **Generate OTP**, pulls from Alamia Control Plane (`/api/v1/otp/latest` filtered by account email + `vfs-pk-jp`), and falls back seamlessly to Operator Console `MANUAL OTP REQUIRED`.
   - Supports operator-triggered **Regenerate OTP** (30s cooldown) and detects `"incorrect or expired OTP"` to re-prompt cleanly.
   - Clicks **Continue** once VFS enables it after **Verify**.
6. **`select_date_and_slot` (`/book-appointment`):**
   - Wait up to 12s for calendar `td.date-availiable` to render (advancing `button.fc-next-button` up to 3 months if needed).
   - Click available date -> wait up to 10s for Standard timeslot radios (`input[name="SlotRadio"][id^="STRadio"]`, avoiding Premium Lounge `PLRadio*` +USD 37 and avoiding the Appointment Type radio `mat-radio-*`).
   - Wait for **Continue** to enable and click it.
7. **`skip_services` (`/services`):** Wait for `/services` to load and click **Continue** (skips optional paid add-ons: Premium Lounge USD 37, Prime Time USD 37, Courier USD 19).
8. **`review_and_pay_online` (`/review-pay`):**
   - Wait up to 15s for `"Loading, please wait"` to finish and render the mandatory Terms & Conditions checkboxes (`input[type="checkbox"]:visible` / `mat-checkbox`).
   - Check Terms -> click **Pay Online** -> click **Continue** on the confirmation modal (fires `POST /appointment/schedule`, returning `RequestRefNo`, `appointmentDate`, `appointmentTime`, `DigitalSignature`).
   - **Stop cleanly on `https://online.vfsglobal.com/PG-Component/Payment/PXP`**, report `AWAITING_PAYMENT` (`RequestRefNo`) to Control Plane, and fire the audible operator alert.

---

## 4. Troubleshooting & Recovery
- **`401 Session Expired`:** Re-sign in inside that account's Chrome window and click **Resume Route** in the Console.
- **`429001` Account Restricted:** That account is automatically quarantined for 24h; the Console rotates to your next healthy Japan account automatically.
- **`COOLDOWN_OTP_BLOCK` (2h VFS Email Block):** Account is quarantined for 2.5h; add another Japan Gmail account or let the Console rotate to the next healthy booker account.
- **Need to Unlock an Unverified Path (e.g. Karachi or Tourism):** Record one walk-through up to the payment screen with **Alamia Discovery Studio** and send the auto-redacted `*.discovery-package.json` file.

---

## 5. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Hamza Tariq | `AX3104821` | `JPIA` (Islamabad) | `SHORT_STAY` | `Short Stay - Business` | `JAPB` |
| Usman Farooq | `AX3104822` | `JPIA` (Islamabad) | `JAPD` (Long stay) | `Long Term Stay with Certificate of Eligibility` | — |
| Ayesha Siddiqui | `AX3104823` | `JPIA` (Islamabad) | `SHORT_STAY` | `Short Stay - Visiting Family and Friends` | — |
| Zainab Malik | `AX3104824` | `JAPB` (Karachi) | `SHORT_STAY` | `Short Stay - Tourism` | — |
| Bilal Mahmood | `AX3104825` | `JAPB` (Karachi) | `LSSS` (Long stay) | `Long Term Stay with Certificate of Eligibility` | — |
