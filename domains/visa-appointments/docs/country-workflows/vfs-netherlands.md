# Country Playbook — VFS Global Netherlands (`vfs-pk-nl`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/nld`
- **Route Config:** [`domains/visa-appointments/routes/vfs-netherlands/route.json`](../../routes/vfs-netherlands/route.json)
- **Latest Live Capture:** `pkg_sess_1796037754534` (**Workflow Captured through `/review-pay` & `POST /appointment/schedule`** on `NISL :: Default_Netherlands_Pakistan :: TR`, 2026-11-30, Zero-PII verified), plus `pkg_sess_1796021718439` & `pkg_sess_1796019292312`.
- **Pass-Through VFS Service Fee:** ~PKR 7,718 (~USD \$27.50, inclusive of VAT; official Schengen visa fee €90 paid at center).

---

## 1. Verbatim Visa Centers, Categories & Sub-Categories (`catalog`)

- **Centers (Verbatim):**
  - `NISL` — `Netherlands Islamabad`
  - `NKAR` — `Netherlands Karachi`
  - `NLAH` — `Netherlands Lahore`
- **Appointment Category:**
  - `Default_Netherlands_Pakistan` — `Schengen Visa`
- **Sub-Categories (Verbatim):**
  - `BUS` — `Business`
  - `FF` — `Family And Friends Visit`
  - `OTV` — `Other (including medical, airport transit, visa facilitation, official visit, Study, seafarer)`
  - `TR` — `Tourist` (`NISL`/`NLAH`) / `Tourism` (`NKAR`)
- **Observed Timers:**
  - Step-1 `/application-detail`: ~`33s` countdown timer.
  - Step-2 `/your-details`: ~`29s` Save countdown timer.
  - Step-7 `/review-pay`: ~`31s` cooldown timer if confirmation **Continue** is retried (`POST /appointment/schedule` may return `409`/`429` if hammered).

## 2. Live-Verified Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/pak/en/nld/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code`, `category_code`, and `sub_category_code`, respecting the dynamic Step-1 countdown timer. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled (`CheckIsSlotAvailable` returns `409`/empty).
3. **`fill_and_save_applicants`:** Fill standard VFS applicant fields (`firstName`, `lastName`, `gender`, `dateOfBirth`, `nationality`, `passportNumber`, `passportExpirtyDate`, `dialCode`, `contactNumber`, `emailId`), wait out the ~`29s` Save countdown timer, and click **Save**.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary** → advances **directly to `/pak/en/nld/book-appointment`** *(CONFIRMED LIVE: no applicant OTP step on Netherlands!)*.
5. **`select_date_and_slot`:** Advance calendar months (`button.fc-next-button`) if needed, select earliest date + Standard (`#STRadio1`) timeslot, and click **Continue**.
6. **`skip_services`:** On `/pak/en/nld/services`, click **Continue** (`POST /vas/mapvas`).
7. **`review_and_pay_online`:** On `/pak/en/nld/review-pay`, check Terms & Conditions (`TnCConsentAndAcceptance` / optional `CanVFSReachoutToApplicant`), click **Pay Online** (`#trigger`), confirm modal **Continue** (`POST /appointment/schedule`, handling any ~`31s` timer), and stop cleanly once Payment Gateway / `RequestRefNo` is reached.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Kashif Anwar | `AX3104830` | `NISL` (Islamabad) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `BUS` (`Business`) | `NLAH` |
| Hina Sheikh | `AX3104831` | `NKAR` (Karachi) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `TR` (`Tourism`) | — |
| Maryam Iqbal | `AX3104832` | `NLAH` (Lahore) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `FF` (`Family And Friends Visit`) | — |
| Salman Butt | `AX3104833` | `NISL` (Islamabad) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `OTV` (`Other (...)`) | — |
