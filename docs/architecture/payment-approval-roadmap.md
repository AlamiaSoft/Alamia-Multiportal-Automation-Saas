# Future Roadmap (`P4`): PCI-Safe Authorized Payment Automation

**Status:** Planned for `P4` (Laravel 13 Control Plane) — **Not implemented in v1 CLI**  
**Current v1 Behavior:** All execution adapters stop cleanly at the Payment Checkpoint (`STOPPED_BEFORE_PAYMENT`) and hand off the `RequestRefNo` + live browser session to agency staff for manual payment (with audible / WhatsApp / voice-call alerting in `P3.5`).

---

## 1. Architectural Goal

Enable agencies (such as KamalExpress) to run **complete end-to-end automated bookings** — including portal checkout using **dedicated, spend-capped virtual or real cards** — when clients have explicitly opted in and authorized the agency to book and pay on their behalf, **without ever storing raw card PAN/CVV in our application database (PostgreSQL)**.

---

## 2. Two Supported Authorization Modes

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
