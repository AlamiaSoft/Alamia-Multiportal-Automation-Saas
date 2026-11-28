# Country Playbook — VFS Global Netherlands (`vfs-pk-nl`)

- **Portal Base URL:** `https://visa.vfsglobal.com/pak/en/nld`
- **Route Config:** [`domains/visa-appointments/routes/vfs-netherlands/route.json`](../../routes/vfs-netherlands/route.json)
- **Pass-Through VFS Service Fee:** ~PKR 7,718 (~USD \$27.50, inclusive of VAT; official Schengen visa fee €90 paid at center).

---

## 1. Visa Centers, Categories & Sub-Categories (`catalog`)
- **Centers:**
  - `NKAR` — Netherlands Visa Application Center, Karachi (additional centers synced live via **Sync Live Catalog**).
- **Appointment Categories & Sub-Categories:** Default Short Stay (`Default_Netherlands_Pakistan`) and all sub-categories synced directly via **Sync Live Catalog**.

## 2. Exact Executable Step Sequence (`workflow_steps`)
1. **`start_new_booking`:** Click **Start New Booking** on `/dashboard`.
2. **`select_appointment_details`:** Strictly select the client's `location_code`, `category_code`, and `sub_category_code`. Exits cleanly with `NO_SLOTS_AVAILABLE` if **Continue** is disabled.
3. **`fill_and_save_applicants`:** Fill all applicant fields on `/your-details`, handle any dynamic VFS Save countdown timer, and support **Add another applicant** for group bookings.
4. **`summary_continue`:** Click **Continue** on **Your Details Summary**.
5. *(No `verify_otp` step — VFS Netherlands skips applicant OTP completely: `verification_policy.channels = ["none"]`.)*
6. **`select_date_and_slot`:** Picks earliest matching date & timeslot.
7. **`skip_services`:** Advances past optional VAS (`POST /vas/mapvas`).
8. **`review_and_pay_online`:** Accepts Terms checkboxes, clicks **Pay Online**, captures `RequestRefNo`, and **stops on `/PG-Component/Payment/PXP`** with an audible operator alert.
