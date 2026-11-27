# Future Roadmap (`P4`): HITL-Approved Payment Automation

**Status:** Planned for `P4` (Laravel 13 Control Plane) — **Not implemented in v1 CLI**  
**Current v1 Behavior:** All execution adapters stop cleanly at the Payment Checkpoint (`STOPPED_BEFORE_PAYMENT`) and hand off the `RequestRefNo` + live browser session to agency staff for manual payment.

---

## 1. Architectural Goal

Enable agencies (such as KamalExpress) to authorize the Control Plane to complete portal payments **without ever storing raw card PAN/CVV in PostgreSQL** and **always requiring explicit human approval** before funds are charged.

## 2. PCI-Safe Payment Approval Flow

```text
[Worker locks slot -> POST /appointment/schedule -> RequestRefNo + Amount]
                                │
                                ▼
[Control Plane emits HITL Payment Approval Challenge (PWA Push + Dashboard)]
  "Approve payment of €85.00 for Client X — VFS Netherlands (NKAR, Ref: ...)?
   [Approve & Pay]   [Reject]"
                                │
                  (Explicit Admin Confirmation)
                                │
                                ▼
[Control Plane issues single-use / spend-capped tokenized virtual card ref]
                                │
                                ▼
[Worker submits payment -> if 3DS / Issuer OTP requested -> resolves via
 existing OTP Webhook (keportal.alamiaconnect.com) or Manual HITL fallback]
                                │
                                ▼
[Evidence-backed receipt verification -> BookingTask marked CONFIRMED]
```

## 3. Non-Negotiable Security Invariants
1. **Zero Raw Card Data in Our DB:** Card credentials must be held by a PCI-DSS compliant vault or virtual card issuer (e.g., Stripe Issuing / spend-capped single-use virtual cards) and referenced only by opaque vault tokens.
2. **Per-Transaction Spend Cap & Expiry:** Every approved payment token is scoped to the exact appointment amount (`amount` + `currency`) and expires automatically if unused.
3. **Explicit HITL Approval Audit:** Every approval records `approved_by_user_id`, `approved_at`, `amount`, `currency`, `route_code`, `client_id`, and `reference_number` in an immutable audit log.
4. **3DS / Bank Issuer OTP:** Uses the same unified OTP webhook pipeline (`WebhookOtpProvider` + `ManualHitlOtpProvider` fallback) already documented in [`otp-ingestion-architecture.md`](otp-ingestion-architecture.md).
