# Country Playbook — VFS Global Netherlands (`vfs-pk-nl`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/nld`
- **Route Config:** [`domains/visa-appointments/routes/vfs-netherlands/route.json`](../../routes/vfs-netherlands/route.json)
- **Latest Live Capture:** `pkg_sess_1796021718439` & `pkg_sess_1796019292312` (2026-11-30, Zero-PII verified, exact `/master/*` API codes, no slots available at capture time)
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
  - Step-1 `/application-detail`: ~`33s` countdown timer (`[COUNTDOWN_TIMER] observed_seconds=33`).

## 2. Exact Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code`, `category_code`, and `sub_category_code`, respecting the dynamic Step-1 countdown timer. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled (`CheckIsSlotAvailable` returns `409`/empty).
3. **`fill_and_save_applicants`:** Fill all applicant fields on `/your-details`, handle any dynamic VFS Save countdown timer, and support **Add another applicant** for group bookings *(pending end-to-end live capture once a Netherlands slot opens)*.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. *(No `verify_otp` step — VFS Netherlands skips applicant OTP: `verification_policy.channels = ["none"]`, pending live slot confirmation.)*
6. **`select_date_and_slot`:** Picks earliest matching date & Standard (`STRadio*`) timeslot.
7. **`skip_services`:** Advances past optional VAS.
8. **`review_and_pay_online`:** Accepts Terms checkboxes, clicks **Pay Online**, captures `RequestRefNo`, and **stops on `/PG-Component/Payment/PXP`** with an audible operator alert.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Kashif Anwar | `AX3104830` | `NISL` (Islamabad) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `BUS` (`Business`) | `NLAH` |
| Hina Sheikh | `AX3104831` | `NKAR` (Karachi) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `TR` (`Tourism`) | — |
| Maryam Iqbal | `AX3104832` | `NLAH` (Lahore) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `FF` (`Family And Friends Visit`) | — |
| Salman Butt | `AX3104833` | `NISL` (Islamabad) | `Default_Netherlands_Pakistan` (`Schengen Visa`) | `OTV` (`Other (...)`) | — |
