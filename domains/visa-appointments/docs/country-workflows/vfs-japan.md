# Country Playbook — VFS Global Japan (`vfs-pk-jp`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/jpn`
- **Route Config:** [`domains/visa-appointments/routes/vfs-japan/route.json`](../../routes/vfs-japan/route.json)
- **Pass-Through VFS Service Fee:** PKR 3,500 (~USD \$12.50, paid online at booking; official Japan visa fee is PKR 0 for Pakistani nationals).

---

## 1. Visa Centers, Categories & Sub-Categories (`catalog`)
- **Centers:**
  - `JPIA` — Japan Visa Application Center, Islamabad
  - `JAPB` — Japan Visa Application Centre, Karachi
- **Appointment Categories & Sub-Categories (Exact Verbatim VFS Labels — Verified via Discovery Studio `sess_1795867349469`):**
  - **`Long stay`** (API category code `JAPD` on `JPIA` Islamabad; `LSSS` on `JAPB` Karachi):
    - `Long Term Stay with Certificate of Eligibility`
  - **`Short Stay`** (`SHORT_STAY`):
    - `Short Stay - Business`
    - `Short Stay - Tourism`
    - `Short Stay - Visiting Family and Friends`
  - *(Worker strictly enforces the client's `category_code` and `sub_category_code` and refuses to guess defaults.)*

## 2. Exact Live-Verified Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/dashboard`.
2. **`select_appointment_details` (`/application-detail`):** Strictly select client's `location_code` (Center), `category_code` (`Long stay` vs `Short Stay`), and `sub_category_code`. Dynamically watch for either **Continue** enabling (`Earliest available slot...`), VFS's *"no appointment slots are currently available"* banner, or a dynamic Step-1 `"Please wait N seconds"` countdown timer (observed `31s` on Long Stay).
3. **`fill_and_save_applicants`:** Fill all 10 fields on `/your-details` (`DD/MM/YYYY` dates, exact `^Male$`/`^Female$` match, `#dateOfBirth`, `#passportExpirtyDate`, `placeholder="44"`, `placeholder="012345648382"`). Dynamically parse VFS's `"Please wait N seconds before saving"` warning (~20–30s), wait `N + 2` seconds, and retry **Save** until **Your Details Summary** renders (up to 12s). Repeat via **Add another applicant** for multi-applicant bookings.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. **`verify_otp`:**
   - **Channel:** `email_otp` (sent to `portal_account_email` — check the logged-in VFS account inbox & spam folder).
   - Clicks **Generate OTP**, tries `WebhookOtpProvider` (`keportal.alamiaconnect.com/api/otp/webhook`), falls back to Operator Console `MANUAL OTP REQUIRED`.
   - Supports operator-triggered **Regenerate OTP** (waits out 30s cooldown) and detects `"incorrect or expired OTP"` to re-prompt cleanly.
   - Clicks **Continue** once VFS enables it after **Verify**.
6. **`select_date_and_slot` (`/book-appointment`):**
   - Wait up to 12s for calendar `td.date-availiable` to render (advancing `button.fc-next-button` up to 3 months if needed).
   - Click available date -> wait up to 10s for Standard timeslot radios (`input[name="SlotRadio"][id^="STRadio"]`, avoiding Premium Lounge `PLRadio*` +USD 37 and avoiding the Appointment Type radio `mat-radio-*`).
   - Wait for **Continue** to enable and click it.
7. **`skip_services` (`/services`):** Wait for `/services` to load and click **Continue** (skips optional paid add-ons: Premium Lounge USD 37, Prime Time USD 37, Courier USD 19).
8. **`review_and_pay_online` (`/review-pay`):**
   - Wait up to 15s for `"Loading, please wait"` to finish and render the mandatory Terms & Conditions checkbox (`input[type="checkbox"]:visible`).
   - Check Terms -> click **Pay Online** -> click **Continue** on the confirmation modal (fires `POST /appointment/schedule`, returning `RequestRefNo`, `appointmentDate`, `appointmentTime`, `DigitalSignature`).
   - **Stop cleanly on `https://online.vfsglobal.com/PG-Component/Payment/PXP`** and fire the audible operator alert.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Hamza Tariq | `AX3104821` | `JPIA` (Islamabad) | `SHORT_STAY` | `Short Stay - Business` | `JAPB` |
| Usman Farooq | `AX3104822` | `JPIA` (Islamabad) | `JAPD` (Long stay) | `Long Term Stay with Certificate of Eligibility` | — |
| Ayesha Siddiqui | `AX3104823` | `JPIA` (Islamabad) | `SHORT_STAY` | `Short Stay - Visiting Family and Friends` | — |
| Zainab Malik | `AX3104824` | `JAPB` (Karachi) | `SHORT_STAY` | `Short Stay - Tourism` | — |
| Bilal Mahmood | `AX3104825` | `JAPB` (Karachi) | `LSSS` (Long stay) | `Long Term Stay with Certificate of Eligibility` | — |
