# Country Playbook — VFS Global Austria (`vfs-pk-at`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/aut`
- **Route Config:** [`domains/visa-appointments/routes/vfs-austria/route.json`](../../routes/vfs-austria/route.json)
- **Live End-to-End Verification:** `pkg_sess_1796018884825` (full booking flow to `/PG-Component/Payment/PXP` → `payments.kalixa.com/iCheckout`) & `pkg_sess_1796020900499` (exact `/master/*` API codes, Zero-PII verified, 2026-11-30)

---

## 1. Verbatim Visa Centers, Categories & Sub-Categories (`catalog`)

- **Centers (Verbatim):**
  - `AVACISB` — `Austria Visa Application Centre, Islamabad`
  - `AUTVACKHI` — `Austria Visa Application Centre, Karachi`
  - `AUTVACLHE` — `Austria Visa Application Centre, Lahore`
- **Appointment Categories (Verbatim):**
  - `Default_Austria_Pakistan` — `Austria Visa`
    - Sub-Categories:
      - `Visa` — `Visa C`
      - `LGS` — `Visa D`
  - `AUDL` — `Austria - Legalization`
- **Observed Timers:**
  - Step-2 `/your-details`: ~`29s` Save countdown timer (`[COUNTDOWN_TIMER] observed_seconds=29`).

## 2. Live-Verified Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/pak/en/aut/dashboard`.
2. **`select_appointment_details`:** Strictly select Center (`#AUTVACKHI` / `#AVACISB` / `#AUTVACLHE`), Category (`#Default_Austria_Pakistan` = `Austria Visa`), and Sub-Category (`Visa C` / `Visa D`), then click **Continue**. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled.
3. **`fill_and_save_applicants`:** Fill standard VFS applicant fields on `/pak/en/aut/your-details` (`Enter your first name`, `Enter your last name`, `Enter passport number`, `44`, `012345648382`, `Enter Email Address`, DOB, Expiry, Gender, Nationality), wait out the ~`29s` dynamic Save countdown timer, and click **Save**.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. **`human_verification` (optional):** If VFS renders a pre-OTP CAPTCHA disabling **Generate OTP**, pauses cleanly for operator resolution; otherwise advances immediately when **Generate OTP** is enabled.
6. **`verify_otp`:** Clicks **Generate OTP** (`POST /appointment/applicantotp`), resolves 6-digit email OTP (`#mat-input-9`), clicks **Verify**, then **Continue**.
7. **`select_date_and_slot`:** On `/pak/en/aut/book-appointment`, advances calendar months via `button.fc-next-button` if needed, picks earliest available date (`td.date-availiable`), selects Standard timeslot (`#STRadio*` / `SlotRadio`), and clicks **Continue**.
8. **`skip_services`:** On `/pak/en/aut/services`, clicks **Continue** to skip paid add-ons.
9. **`review_and_pay_online`:** On `/pak/en/aut/review-pay`, checks Terms (`#mat-mdc-checkbox-0-input`), clicks **Pay Online** (`#trigger`), confirms modal **Continue** (`POST /appointment/schedule`), and **stops cleanly on `/PG-Component/Payment/PXP` / `payments.kalixa.com/iCheckout`** with an audible operator alert.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Hassan Raza | `AX3104826` | `AVACISB` (Islamabad) | `Default_Austria_Pakistan` (`Austria Visa`) | `Visa` (`Visa C`) | `AUTVACLHE` |
| Fatima Noor | `AX3104827` | `AUTVACKHI` (Karachi) | `Default_Austria_Pakistan` (`Austria Visa`) | `Visa` (`Visa C`) | — |
| Omar Qureshi | `AX3104828` | `AUTVACLHE` (Lahore) | `Default_Austria_Pakistan` (`Austria Visa`) | `LGS` (`Visa D`) | — |
| Sana Javeed | `AX3104829` | `AVACISB` (Islamabad) | `AUDL` (`Austria - Legalization`) | *(none)* | — |
