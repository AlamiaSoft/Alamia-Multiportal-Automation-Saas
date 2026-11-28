# Country Playbook — VFS Global Japan (`vfs-pk-jp`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/jpn`
- **Route Config:** [`domains/visa-appointments/routes/vfs-japan/route.json`](../../routes/vfs-japan/route.json)
- **Pass-Through VFS Service Fee:** PKR 3,500 (~USD \$12.50, paid online at booking; official Japan visa fee is PKR 0 for Pakistani nationals).

---

## 1. Visa Centers, Categories & Sub-Categories (`catalog`)
- **Centers:**
  - `JPIA` — Japan Visa Application Center, Islamabad
  - `JAPB` — Japan Visa Application Centre, Karachi
- **Appointment Categories & Sub-Categories (Exact VFS Labels):**
  - **`Long Stay`** (`JAPC`)
  - **`Short Stay`** (`SHORT_STAY`):
    - `Short Stay - Business`
    - `Short Stay - Tourism`
    - `Short Stay - Visiting Family and Friends`
  - *(Worker strictly enforces the client's `category_code` and `sub_category_code` and refuses to guess defaults.)*

## 2. Exact Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code` (Center), `category_code` (Long Stay vs Short Stay), and `sub_category_code`. If slots are closed, **Continue** remains disabled (`NO_SLOTS_AVAILABLE`).
3. **`fill_and_save_applicants`:** Fill all 10 fields on `/your-details` (`DD/MM/YYYY` dates, exact `Male`/`Female` match). Dynamically parse VFS's `"Please wait N seconds before saving"` warning (typically ~20–30s), wait `N + 2` seconds, and retry **Save** until **Your Details Summary** renders. Repeat via **Add another applicant** for multi-applicant bookings.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. **`verify_otp`:**
   - **Channel:** `email_otp` (sent to `portal_account_email` — check the logged-in VFS account inbox & spam folder).
   - Clicks **Generate OTP**, tries `WebhookOtpProvider` (`keportal.alamiaconnect.com/api/otp/webhook`), falls back to Operator Console `MANUAL OTP REQUIRED`.
   - Supports operator-triggered **Regenerate OTP** (waits out 30s cooldown) and detects `"incorrect or expired OTP"` to re-prompt cleanly.
   - Clicks **Continue** once VFS enables it after **Verify**.
6. **`select_date_and_slot`:** Picks earliest matching date & timeslot on `/book-appointment`.
7. **`skip_services`:** Advances past optional VAS.
8. **`review_and_pay_online`:** Accepts Terms checkboxes, clicks **Pay Online**, captures `RequestRefNo` from `POST /appointment/schedule`, and **stops on `/PG-Component/Payment/PXP`** with an audible operator alert.
