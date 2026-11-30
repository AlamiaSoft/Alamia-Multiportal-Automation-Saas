# Country Playbook — VFS Global Hungary (`vfs-pk-hu`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/hun`
- **Route Config:** [`domains/visa-appointments/routes/vfs-hungary/route.json`](../../routes/vfs-hungary/route.json)
- **Latest Live Capture:** `pkg_sess_1796023948690` (**Full End-to-End to CCAvenue Payment Gateway** on `LHE :: CVI :: STU` + `ISB :: STP :: STD` workflow captured, 2026-11-30, Zero-PII verified) & `pkg_sess_1796021953335`
- **Shared Schengen Representation:** Covers **Hungary**, **Estonia**, and **Lithuania** submissions from Pakistan on this single portal.
- **Post-Submission Verification Call:** Strictly **post-submission** — Hungary calls the applicant's filed phone number **4–6 days before the booked appointment date**. There is no inline phone-call blocker during booking, but operators must ensure the applicant's reachable phone number is filed accurately and remind the client to answer the confirmation call.

---

## 1. Verbatim Visa Centers, Categories & Sub-Categories (`catalog`)

- **Centers (Verbatim):**
  - `ISB` — `Hungary Visa Application Centre, Islamabad` *(verified)*
  - `LHE` — `Hungary Visa Application Centre, Lahore` *(verified)*
  - `KHI` — `Hungary Visa Application Centre, Karachi` *(observed in `/master/center`; per-center categories `PENDING` independent sync)*
- **Appointment Categories & Sub-Categories (Verbatim on `ISB` & `LHE`):**
  - `CVI` — `C Visa Short Stay`
    - `BUS` (`Business`), `CON` (`Conference`), `CUL` (`Cultural`), `MED` (`Medical`), `RES` (`Research`), `STU` (`Short term Study`), `SPO` (`Sports Competition`), `TOU` (`Tourism`), `VIA` (`Visiting family members or friends`)
  - `DVI` — `D Visa Long Stay`
    - `DCWC` (`Digital Nomad/ White Card`), `FAR` (`Family Reunification Visa`), `GUS` (`Guest self-employment`), `INT` (`Intra-corporate Transfer`), `MET` (`Medical Treatment`), `REV` (`Research Visa`), `SEA` (`Seasonal Employment`), `TRS` (`Traineeship Visa`), `TRI` (`Training`)
  - `STP` — `Student Visa Long Term`
    - `STD` (`Study`)
- **Observed Timers:**
  - Step-1 `/application-detail`: ~`31–33s` countdown timer; Step-2 `/your-details`: ~`29s` Save countdown timer.

## 2. Live-Verified Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/pak/en/hun/dashboard`.
2. **`select_appointment_details`:** Strictly select Center, Category, and Sub-Category, respecting the Step-1 countdown timer. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled.
3. **`fill_and_save_applicants`:** Fill standard VFS applicant fields on `/pak/en/hun/your-details`, wait out the ~`29s` Save countdown timer, and click **Save**.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary** → advances **directly to `/pak/en/hun/book-appointment`** *(NO applicant OTP step on Hungary!)*.
5. **`select_date_and_slot`:** Advance calendar months via `button.fc-next-button` if needed, select earliest date + Standard (`#STRadio*`) timeslot, click **Continue** → advances **directly to `/pak/en/hun/review-pay`** *(NO `/services` screen on Hungary!)*.
6. **`review_and_pay_online`:** Accept Terms (`#mat-mdc-checkbox-0-input`), click **Pay Online** (`#trigger`) + confirmation modal **Continue** (`POST /appointment/schedule`), and **stop cleanly on `/PG-Component/Payment/CCAvenue` / `secure.ccavenue.ae`** with an audible operator alert.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Faisal Akram | `AX3104834` | `ISB` (Islamabad) | `CVI` (`C Visa Short Stay`) | `TOU` (`Tourism`) | `LHE` |
| Imran Chaudhry | `AX3104835` | `KHI` (Karachi) | `CVI` (`C Visa Short Stay`) | `BUS` (`Business`) | — |
| Nadia Hussain | `AX3104836` | `LHE` (Lahore) | `CVI` (`C Visa Short Stay`) | `VIA` (`Visiting family members or friends`) | — |
| Saad Mirza | `AX3104837` | `ISB` (Islamabad) | `DVI` (`D Visa Long Stay`) | `DCWC` (`Digital Nomad/ White Card`) | — |
| Amna Zafar | `AX3104838` | `ISB` (Islamabad) | `STP` (`Student Visa Long Term`) | `STD` (`Study`) | — |
