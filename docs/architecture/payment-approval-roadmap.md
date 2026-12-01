# Future Roadmap (`P4`): PCI-Safe Authorized Payment Automation

**Status:** Planned for `P4` (Laravel 13 Control Plane) — **Not implemented in v1 CLI**  
**Current v1 Behavior:** All execution adapters stop cleanly at the Payment Checkpoint (`STOPPED_BEFORE_PAYMENT`) and hand off the `RequestRefNo` + live browser session to agency staff for manual payment (with audible / WhatsApp / voice-call alerting in `P3.5`).

---

## 1. Architectural Goal

Enable agencies (such as KamalExpress) and direct B2C users to run **controlled, monetizable, end-to-end automated bookings** — evolving from server-side quota gating (`P4-Lite`) to minimum-balance escrow gating and PCI-safe automated checkout (`P4 Full`) — **without ever storing raw card PAN/CVV in our application database (PostgreSQL)**.

---

## 1.5 Commercial Gating Progression (Quota → Minimum-Balance Escrow)

### Stage 0 (`P4-Lite` — Active for KamalExpress Pilot): Server-Side Quota Gating
- Alamia Admins configure **N allowed bookings per country X** (e.g., `bookings:vfs-pk-jp = 10`) on the tenant in the Laravel 13 Control Plane.
- **Intake + Execution Enforcement:**
  1. **Intake Gate:** Agencies/operators can only keep active queued clients (`QUEUED` + `BOOKING` + `AWAITING_PAYMENT`) for a country up to their remaining server-side quota for that country.
  2. **Pre-Execution Fail-Closed Lease:** Before `VFSUiBooker` runs `execute_booking`, the worker acquires an atomic `booking_lease` (`POST /api/v1/bookings/authorize`). Zero quota / disabled country / unreachable Control Plane blocks execution cleanly.
  3. **Success-Only Deduction + Anti-Leak Audit:** Reaching the Payment Gateway immediately records `AWAITING_PAYMENT` + VFS `RequestRefNo` on the server; quota is **permanently deducted strictly upon successful booking payment (`BOOKED`)**, while failed/no-slot/cancelled runs release the reservation cleanly.

### Stage 1 (`P4 Full` — Commercial B2B + B2C Launch Target): Minimum Required Balance / Escrow Intake Gating
When onboarding self-serve **B2B agencies/agents** and **B2C direct clients** at scale (`100s–1,000s` of queued clients):
- **Client Intake Gate via Minimum Required Balance:**
  - Agents/agencies/B2C users may only add a client file to the active booking queue if their available account/escrow balance covers:
    ```text
    Minimum Required Balance (per client) = Upstream Portal Fee (e.g., $12.50 VFS Japan) + Alamia Platform Fee / %
    ```
  - Queueing `K` active clients requires `Available Balance >= Sum(Minimum Required Balance for 1..K)`, with each queued client's required amount **ring-fenced (soft-held)** so accounts cannot over-queue clients beyond funded capacity.
- **Strict Success-Only Platform Fee Deduction:**
  - Alamia's platform charges/percentage are **deducted strictly and exclusively when the booking payment step completes successfully (`BOOKED`)** with a verified portal confirmation/receipt.
  - If a slot is not secured before the client's deadline, or if booking/payment fails before confirmation, the ring-fenced hold is automatically released/refunded cleanly.
- **Audit & Reconciliation:** Every hold, upstream pass-through charge, platform fee deduction, and release is recorded as an immutable ledger entry linked to `booking_lease_id` and `RequestRefNo`.

---

## 2. Two Supported Payment Authorization Modes (`P4 Full`)

### Mode 1: HITL Approve-to-Pay (Default Safe Mode)
1. Worker locks slot -> `POST /appointment/schedule` -> extracts `RequestRefNo` + exact `Amount` & `Currency`.
2. Control Plane emits a push/WhatsApp/dashboard approval challenge:
   *"Approve payment of €85.00 for Client X — VFS Netherlands (Ref: ...)? [Approve & Pay] [Reject]"*
3. Upon explicit agency confirmation, Control Plane mints/authorizes a single-use spend-capped card token.
4. Worker completes checkout inside the live browser, resolves 3DS/Issuer OTP via `WebhookOtpProvider` (or `ManualHitlOtpProvider` fallback), and verifies the payment receipt.

### Mode 2: Pre-Authorized Auto-Checkout (Full Hands-Free End-to-End)
Designed for agencies whose clients sign an explicit opt-in mandate and pre-fund / cap a dedicated booking card:
1. **Explicit Mandate Recorded:** Client record stores `auto_pay_authorized=true`, `max_authorized_amount`, `currency`, `consent_timestamp`, and `authorized_by_user_id`.
2. **PCI-Safe Card Custody (Zero Raw Card Storage in Our DB):**
   - **Preferred (Option A — Virtual Card Issuer API):** Integrate with a virtual card issuer (e.g., **Stripe Issuing**, **Marqeta**, **Wise Business**, or regional commercial virtual card API) that programmatically issues a **single-use, merchant-locked, exact-amount-capped virtual card** at booking time.
   - **Alternative (Option B — Dedicated Agency Card in PCI-DSS Vault):** If the agency uses an existing dedicated capped debit/virtual card (e.g., SadaPay/NayaPay/Payoneer/bank virtual card), the card is entered **once directly into a PCI-DSS Level 1 Vault** (e.g., **Basis Theory**, **Evervault**, or **VGS**) via hosted iframe. Our PostgreSQL DB stores **only the opaque vault token** — never PAN/CVV.
3. **Hard Guardrails Before Submitting Payment:**
   - Verify `portal_checkout_amount <= client.max_authorized_amount` and currency matches.
   - Verify no duplicate booking exists for the same passport number.
   - Verify daily agency spend cap has not been exceeded.
   - Enforce an **idempotency lock** on `RequestRefNo` so retries can never double-charge.
4. **Checkout & 3DS OTP Resolution:**
   - Worker retrieves ephemeral card fields from the PCI Vault / Issuer API in memory only (never logged, never written to disk) and fills the portal's payment gateway form.
   - If the bank triggers **3DS / SMS / Email OTP**, the worker resolves it via `WebhookOtpProvider` (`keportal.alamiaconnect.com/api/otp/webhook`, fed by SMS/email forwarding from the agency's dedicated card phone/inbox) with `ManualHitlOtpProvider` as fallback.
5. **Receipt Verification & Audit Trail:**
   - Worker captures the confirmed appointment PDF / confirmation number, marks the client `BOOKED`, and writes an immutable audit record (`client_id`, `route_id`, `amount`, `currency`, `card_token_ref`, `reference_number`, `receipt_artifact_id`).

---

## 3. Non-Negotiable Security & Compliance Invariants
1. **Zero Raw Card Data in Our DB or Logs:** PAN and CVV must never touch PostgreSQL, `.env`, Redis, application logs, or error traces. All card custody lives in a PCI-DSS Level 1 vault or virtual card issuer.
2. **Hard Per-Booking & Daily Spend Caps:** Both the software guardrail (`max_authorized_amount`) and the underlying virtual/dedicated card cap must enforce strict limits.
3. **Idempotent Charging:** A `RequestRefNo` + `passport_number` lock prevents double-charging on network timeouts or retries.
4. **Immutable Consent & Payment Audit Log:** Every automated payment records the client's opt-in mandate reference, exact amount, timestamp, and verified portal receipt.
5. **3DS / Bank Issuer OTP:** Uses the same unified OTP webhook pipeline (`WebhookOtpProvider` + `ManualHitlOtpProvider` fallback) documented in [`otp-ingestion-architecture.md`](otp-ingestion-architecture.md).
