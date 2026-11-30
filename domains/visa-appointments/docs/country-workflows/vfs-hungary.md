# Country Playbook — VFS Global Hungary (`vfs-pk-hu`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/hun`
- **Route Config:** [`domains/visa-appointments/routes/vfs-hungary/route.json`](../../routes/vfs-hungary/route.json)
- **Latest Live Capture:** `pkg_sess_1796021953335` & `pkg_sess_1796019654961` (2026-11-30, Zero-PII verified, exact `/master/*` API codes, no slots available at capture time)
- **Shared Schengen Representation:** Covers **Hungary**, **Estonia**, and **Lithuania** submissions from Pakistan on this single portal.
- **Post-Submission Verification Call:** Strictly **post-submission** — Hungary calls the applicant's filed phone number **4–6 days before the booked appointment date**. There is no inline phone-call blocker during booking, but operators must ensure the applicant's reachable phone number is filed accurately and remind the client to answer the confirmation call.

---

## 1. Verbatim Visa Centers, Categories & Sub-Categories (`catalog`)

- **Centers (Verbatim):**
  - `ISB` — `Hungary Visa Application Centre, Islamabad`
  - `KHI` — `Hungary Visa Application Centre, Karachi`
  - `LHE` — `Hungary Visa Application Centre, Lahore`
- **Appointment Categories & Sub-Categories (Verbatim):**
  - `CVI` — `C Visa Short Stay`
    - `BUS` (`Business`), `CON` (`Conference`), `CUL` (`Cultural`), `MED` (`Medical`), `RES` (`Research`), `STU` (`Short term Study`), `SPO` (`Sports Competition`), `TOU` (`Tourism`), `VIA` (`Visiting family members or friends`)
  - `DVI` — `D Visa Long Stay`
    - `DCWC` (`Digital Nomad/ White Card`), `Family Reunification Visa`, `Guest self-employment`, `Intra-corporate Transfer`, `Medical Treatment`, `Research Visa`, `Seasonal Employment`, `Traineeship Visa`, `Training`
  - `STP` — `Student Visa Long Term`
- **Observed Timers:**
  - Step-1 `/application-detail`: ~`31s` countdown timer (`[COUNTDOWN_TIMER] observed_seconds=31`).

## 2. Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/pak/en/hun/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code`, `category_code`, and `sub_category_code`, respecting the dynamic Step-1 ~`31s` countdown timer. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled (`CheckIsSlotAvailable` returns `409`/empty).
3. **Steps 3–8 (`/your-details` → OTP confirmation → `/book-appointment` → `/services` → `/review-pay` → Payment Handoff):** Follow standard VFS playbook *(pending end-to-end live capture once a Hungary slot opens)*.


## 3. Synthetic Seed Applicants (`seed-applicants-matrix.csv`)
Zero-PII test applicants in [`seed-applicants-matrix.csv`](./seed-applicants-matrix.csv) covering all centers, categories, and sub-categories:

| Applicant | Passport | Center | Category | Sub-Category | Fallback |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Faisal Akram | `AX3104834` | `ISB` (Islamabad) | `CVI` (`C Visa Short Stay`) | `TOU` (`Tourism`) | `LHE` |
| Imran Chaudhry | `AX3104835` | `KHI` (Karachi) | `CVI` (`C Visa Short Stay`) | `BUS` (`Business`) | — |
| Nadia Hussain | `AX3104836` | `LHE` (Lahore) | `CVI` (`C Visa Short Stay`) | `VIA` (`Visiting family members or friends`) | — |
| Saad Mirza | `AX3104837` | `ISB` (Islamabad) | `DVI` (`D Visa Long Stay`) | `DCWC` (`Digital Nomad/ White Card`) | — |
| Amna Zafar | `AX3104838` | `ISB` (Islamabad) | `STP` (`Student Visa Long Term`) | *(none)* | — |
