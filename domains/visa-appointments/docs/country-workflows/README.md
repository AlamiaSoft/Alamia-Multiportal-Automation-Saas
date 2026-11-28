# Country Workflow Playbooks — Visa Appointments Domain

**Architecture Principle:** We do **not** write separate slot checkers or bookers per country. One shared, country-agnostic `VFSAdapter` + `VFSUiBooker` dynamically executes the ordered `route_config.workflow_steps`, `route_config.catalog`, and `route_config.verification_policy` declared in each country's `route.json`.

> **Non-Negotiable Rule — Zero Assumed / Invented Fallbacks (All Routes):**
> Workers and pollers must **never** guess, invent, or fall back to an arbitrary default Visa Center, Appointment Category, Sub-Category, Gender, or Nationality. If a client record is missing a required field (`CLIENT_CONFIG_INCOMPLETE` / `CLIENT_SUBCATEGORY_REQUIRED`) or the requested option does not exist on the portal (`CATALOG_OPTION_NOT_FOUND`), the worker must **fail cleanly and alert the operator** instead of booking the wrong visa type.

---

## Master Country Comparison Matrix

| Route Code | Country / Portal | Centers (`vac_codes`) | Save Timer | Verification Channel(s) | OTP Recipient | Pre-OTP CAPTCHA | Pass-Through Portal Fee | Playbook |
| :--- | :--- | :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| **`vfs-pk-jp`** | Japan (VFS PK) | `JPIA` (Islamabad), `JAPB` (Karachi) | Dynamic (`Please wait N seconds`) | `email_otp` (30s Regenerate cooldown) | `portal_account_email` (login inbox) | No | PKR 3,500 (~USD \$12.50) | [vfs-japan.md](vfs-japan.md) |
| **`vfs-pk-nl`** | Netherlands (VFS PK) | `NKAR` (Karachi) | Dynamic (`Please wait N seconds`) | `none` (No applicant OTP) | N/A | No | ~PKR 7,718 (~USD \$27.50) | [vfs-netherlands.md](vfs-netherlands.md) |
| **`vfs-pk-at`** | Austria (VFS PK) | `AUTVACLHE` (Lahore), `AVACISB` (Islamabad) | Dynamic | `email_otp` | `portal_account_email` | **Yes** | ~€37.50 (~PKR 12,038) | *(uses `route.json`)* |
| **`gvc-pk-gr`** | Greece (GVCW PK) | Islamabad, Lahore | None | `email_otp` / CAPTCHA | `applicant_email` | **Yes** | €30.00 (~PKR 9,600) | *(legacy GVC baseline)* |
| **`bls-es` / `bls-it`** *(P3.7 R&D)* | Spain / Italy (BLS) | TBD | TBD | `email_otp` + `sms_otp` + `selfie_liveness` | `applicant_phone` / remote client | **Yes** | Varies | *(Planned R&D)* |

---

## Supported Verification Channel Taxonomy (`route_config.verification_policy.channels`)
- `none` — No applicant verification step (e.g., VFS Netherlands).
- `email_otp` — 6-digit OTP sent to `portal_account_email` or `applicant_email` (auto-resolved via `WebhookOtpProvider` + `ManualHitlOtpProvider` fallback).
- `sms_otp` — SMS OTP sent to `applicant_phone` or `agency_sim`.
- `voice_call` — Automated phone call confirmation.
- `selfie_liveness` — Remote applicant camera/liveness session handoff (planned `P3.7`).

---

## Executable Playbook Step Registry (`route_config.workflow_steps`)
Every VFS `route.json` declares an ordered list of steps executed by `VFSUiBooker`:
1. `start_new_booking` — Clicks **Start New Booking** on `/dashboard`.
2. `select_appointment_details` — Strictly selects client's **Visa Center -> Appointment Category -> Sub-Category** from `route_config.catalog` and verifies **Continue** is enabled.
3. `fill_and_save_applicants` — Fills 1 or more applicants (`Add another applicant` for groups) and handles dynamic VFS Save countdown timers.
4. `summary_continue` — Clicks **Continue** on **Your Details Summary**.
5. `verify_otp` — *(Included only on OTP-enabled routes)* Clicks **Generate OTP**, resolves via webhook/HITL with **Regenerate OTP** (30s cooldown) & incorrect/expired retry, then clicks **Continue**.
6. `select_date_and_slot` — Selects earliest matching available calendar date and timeslot.
7. `skip_services` — Advances past optional Value-Added Services (VAS).
8. `review_and_pay_online` — Accepts Terms checkboxes, clicks **Pay Online**, captures `RequestRefNo`, and **stops strictly on the live Payment Gateway**.
