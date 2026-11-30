# Country Playbook — VFS Global Hungary (`vfs-pk-hu`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/hun`
- **Route Config:** [`domains/visa-appointments/routes/vfs-hungary/route.json`](../../routes/vfs-hungary/route.json)
- **Latest Live Capture:** `pkg_sess_1796019654961` (2026-11-30, Zero-PII verified, no slots available at capture time)
- **Shared Schengen Representation:** Covers **Hungary**, **Estonia**, and **Lithuania** submissions from Pakistan on this single portal.
- **Post-Submission Verification Call:** Strictly **post-submission** — Hungary calls the applicant's filed phone number **4–6 days before the booked appointment date**. There is no inline phone-call blocker during booking, but operators must ensure the applicant's reachable phone number is filed accurately and remind the client to answer the confirmation call.

---

## 1. Verbatim Visa Centers, Categories & Sub-Categories (`catalog`)

- **Centers Observed in Dropdown:**
  - `ISB` — `Hungary Visa Application Centre, Islamabad` *(verified API code `ISB`)*
  - *(Observed in dropdown: `Hungary Visa Application Centre, Karachi`, `Hungary Visa Application Centre, Lahore` — API codes pending live selection / Sync Live Catalog; do not guess.)*
- **Appointment Categories & Sub-Categories (Verbatim):**
  - `CVI` — `C Visa Short Stay`
    - `Business` (`BUS`), `Conference` (`CON`), `Cultural`, `Medical`, `Research`, `Short term Study`, `Sports Competition`, `Tourism`, `Visiting family members or friends`
  - `DVI` — `D Visa Long Stay`
    - `Digital Nomad/ White Card` (`DCWC`), `Family Reunification Visa`, `Guest self-employment`, `Intra-corporate Transfer`, `Medical Treatment`, `Research Visa`, `Seasonal Employment`, `Traineeship Visa`, `Training`
  - *(Observed in dropdown: `Student Visa Long Term` — API code and sub-categories pending live selection / Sync Live Catalog.)*
- **Observed Timers:**
  - Step-1 `/application-detail`: ~`31s` countdown timer (`[COUNTDOWN_TIMER] observed_seconds=31`).

## 2. Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/pak/en/hun/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code`, `category_code`, and `sub_category_code`, respecting the dynamic Step-1 ~`31s` countdown timer. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled (`CheckIsSlotAvailable` returns `409`/empty).
3. **Steps 3–8 (`/your-details` → OTP confirmation → `/book-appointment` → `/services` → `/review-pay` → Payment Handoff):** Follow standard VFS playbook *(pending end-to-end live capture once a Hungary slot opens)*.
