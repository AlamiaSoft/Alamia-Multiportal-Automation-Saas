# Platform Governance, Commercial Controls & Pilot Priorities

**Status:** Architecture direction — adopt progressively  
**Scope:** Cross-cutting principles for Alamia Multi-Portal Automation; applies to the Travel & Visa domain pack first.  
**Audience:** Product, engineering, operations and future platform integrators.

---

## 1. Product principle: workflow value first, governance by design

Alamia must deliver useful, validated automation before investing in a comprehensive enterprise governance surface.

The agency buys the product because it can discover appointment paths, monitor availability, detect suitable slots, execute bookings, handle OTP/MFA checkpoints, and deliver reliable confirmations—not because it has an elaborate policy-management console.

The development sequence is therefore:

1. **P0 — Product capability:** verified portal workflows, route/path coverage, slot availability monitoring, booking execution, OTP/MFA, human-in-the-loop checkpoints, confirmation handling.
2. **P1 — Operational reliability:** workflow validation, account health, safe scheduling, retries, recovery, observability, audit events and support tooling.
3. **P2 — Commercial/platform scale:** self-service agency onboarding, entitlement enforcement, managed resource provisioning, configurable integrations, advanced governance and multi-tenant operations.

This sequence does not defer foundational security. Tenant isolation, credential protection, explicit authorization/consent, applicant-data protection, safe execution limits and auditable consequential actions are mandatory from the pilot onward. What is deferred is building a broad enterprise policy product before the workflows have demonstrated value.

**Guiding rule: workflow capability first; governance by design; enterprise hardening progressively.**

## 2. Platform governance is cross-cutting

Governance must be a platform capability, not a Travel-specific implementation and not a collection of scattered checks.

The future Control Plane should coordinate these policy domains:

- **Tenant governance:** tenant identity, membership, roles, isolation and permissions.
- **Commercial governance:** credit ledger, balance, credit limits, quotas, reservations, settlement and entitlements.
- **Resource governance:** managed email addresses/mailboxes, storage, execution capacity, queues and external provider allocations.
- **Data governance:** data ownership, access, purpose limitation, retention, export, deletion and audit.
- **Operational governance:** rate limits, concurrency, scheduling, account health, workflow availability and service restrictions.
- **Security governance:** secrets, consent, authentication, integration trust, webhook destinations and information egress.

A central policy/entitlement service should expose decisions to protected operations. The UI may reflect permissions, but hiding a button is not enforcement: APIs, workers, webhook delivery and document access must independently enforce the relevant policy.

## 3. Alamia-managed resources and controlled information flows

Alamia should own and operate shared platform infrastructure where doing so improves security, reliability, onboarding and commercial control.

Examples include:

- Alamia-managed email domains, aliases and inbound routing.
- Email/SMS ingestion and webhook delivery infrastructure.
- Worker orchestration, execution environments and platform secrets.
- Platform-managed storage, event processing and audit infrastructure.

For Travel, an Alamia-managed email address can be assigned to a portal account. Official portal messages can then be received, correlated to the tenant/account/request, preserved and processed through a controlled pipeline.

This provides operational control over OTP ingestion and confirmation-letter delivery, and avoids requiring each agency to configure DNS, Cloudflare Workers, webhook secrets or mailbox forwarding.

### 3.1 Separate message receipt from authorized delivery

Receiving an email must not automatically imply that every downstream action is authorized.

For a confirmation or other consequential document, the platform should:

1. Receive and preserve the original message/document securely.
2. Validate source and correlate it to the correct tenant, portal account, applicant and workflow.
3. Record an auditable event and document state.
4. Evaluate the relevant security, authorization and commercial entitlements.
5. Deliver through an approved channel only when policy permits.
6. If delivery is restricted, retain the item safely, notify authorized parties of the restriction where appropriate, and provide a defined resolution and release process.

Commercial restrictions must be disclosed contractually and must not turn customer/applicant documents into indefinite hostages. Data access, portability, retention, legal obligations and post-termination retrieval require explicit policies. Alamia controls service access and chargeable operations—not ownership of agency/applicant data.

### 3.2 Tenant configuration is bounded

Agency configurability must not become unrestricted control over platform infrastructure or information egress.

Agencies may eventually configure approved notification destinations, business rules, event subscriptions and workflow preferences. Alamia retains authority over:

- Permitted event types and sensitive-data classes.
- Destination verification and outbound network restrictions.
- Authentication/signing requirements.
- Rate limits, quotas and retention.
- OTP, credential and applicant-data export policies.
- Platform-level suspension and security controls.

Sensitive events (especially OTPs, credentials and applicant documents) must be denied from external forwarding by default unless a specific, authorized use case and policy explicitly permit it. Webhook delivery requires HTTPS, destination verification, SSRF protections, authentication/signatures, bounded payloads, retries and redacted delivery logs.

## 4. Commercial entitlement and credit governance

Do not scatter checks such as `balance > 0` throughout controllers and workers. Model commercial state and entitlements explicitly.

Potential entitlements include:

- Workspace access.
- Booking intake and execution.
- Execution/monitoring quotas.
- OTP service access.
- Confirmation/document delivery.
- Storage and API/integration access.

Maintain an auditable transaction ledger rather than relying only on a mutable balance field. Chargeable operations should reserve the required credit before work begins, settle against the agreed billable outcome, and support failed-operation release/refund and reconciliation. Prevent concurrent requests from spending the same available credit.

Possible agency states include active, low balance, credit exhausted, suspended and settlement pending. Each state must map to explicit service policies. At minimum, insufficient credit should prevent new chargeable work. Restrictions on already-received confirmations or customer data must follow disclosed contractual rules and defined release/escalation procedures.

## 5. Minimum governance invariants from the pilot

The following are not optional future enterprise features:

1. Tenant-scoped access to accounts, applicants, bookings, OTPs and documents.
2. Secure credential and session handling; no secrets, OTPs or applicant PII in logs or Git.
3. Explicit account-level authorization/consent for automation and OTP retrieval.
4. Portal-specific rate limits and cooldowns must be respected; account pools must not be used to evade portal throttling or anti-abuse controls.
5. Consequential actions and access to sensitive resources are auditable.
6. External integrations and webhook destinations are authenticated and constrained.
7. Workflow execution is bounded by verified workflow coverage and explicit human checkpoints.
8. Customer/applicant data has defined access, retention, export and deletion behavior.

## 6. Travel pilot: prioritize the value chain

The first vertical should prove an end-to-end operational service:

**Discover → Validate → Monitor → Detect → Notify → Book → Confirm → Deliver**

Priority should be given to:

- Country/portal/center/appointment-path discovery and verified coverage.
- Slot availability monitoring against agency/applicant criteria.
- Reliable detection and notification of matching slots.
- Policy-compliant booking execution and safe handling of portal constraints.
- OTP/MFA ingestion and human intervention when required.
- Confirmation capture, correlation and controlled delivery.
- Account/workflow health, failure recovery and operational visibility.

Slot monitoring is a core recurring capability, not merely a helper around booking. It can deliver value through notification-only service as well as authorized booking execution. Availability is controlled by external portals; Alamia must not promise that a slot exists or guarantee a booking time.

Do not build a broad enterprise governance UI before this value chain is validated with real agency operations. Implement the minimum enforcement and audit mechanisms needed to operate safely, then expand them as commercial scale requires.

## 7. Reuse existing OSS before building infrastructure products

For generic capabilities such as email ingestion, parsing, filtering, event normalization and webhook delivery:

1. Identify mature OSS candidates.
2. Verify maintenance activity, security posture, deployment model, API/automation support and license obligations.
3. Reuse or extend the best-fit component.
4. Build only the missing Alamia integration, tenant mapping, policy enforcement or product UX.
5. Avoid creating a new service merely because the capability is easy to implement.

Email-to-webhook is a reusable infrastructure capability, not inherently a Travel-specific feature. Keep the provider/transport adapter separate from Travel-specific OTP parsing and booking logic. Alamia-managed email addresses may be the preferred pilot path where target portals accept them; retain an alternative authorized mailbox integration for portals with provider restrictions.

## 8. Market observation: travel automation services

External services demonstrate that the customer-facing value proposition can be organized around request criteria, continuous slot monitoring, matching-slot detection, booking attempts and confirmation handover. Examples surfaced during research include:

- [VisaBot (visas-bot.com)](https://visas-bot.com/) — advertises 24/7 calendar monitoring and automatic booking for matching Schengen appointment criteria.
- [VFS Visa Bot (vfsvisabot.com)](https://vfsvisabot.com/) — describes request configuration, remote monitoring, booking attempts and confirmation handover; its public page says payment is requested after a reservation and confirmation are verified.
- [Visard](https://www.visard.io/) — describes monitoring, alerts and auto-booking across selected markets.

These are product/operating-model observations only, not a competitor assessment or an endorsement of their claims. Their public pages do not establish their internal technical architecture, portal permissions, monitoring methods or operational controls. Do not infer how they enforce payment or retain control from their marketing pages.

Useful ideas to investigate independently include customer-defined acceptable dates/centers, continuous monitoring, notification-only versus auto-booking modes, explicit booking criteria, human support and clear confirmation handover. Any monitoring cadence and booking behavior must respect each portal's terms, technical constraints and applicable law.

## 9. Architecture integration points

When implementing the full platform, integrate these principles at the following boundaries:

| Boundary | Required enforcement |
|---|---|
| Control Plane API | Tenant authorization, roles, consent, entitlements and policy decisions |
| Resource provisioning | Platform-owned alias/mailbox lifecycle and tenant/account mapping |
| Email/SMS ingress | Source validation, tenant correlation, rate limits and secure event normalization |
| Webhook delivery | Approved destinations, event-level authorization, signing, retries and egress controls |
| Execution lease/worker | Tenant-scoped task, verified workflow, account authorization, quota reservation and safe limits |
| OTP resolver | Consent, sender allowlist, request correlation, expiry, single-use retrieval and redacted logs |
| Confirmation/document service | Secure preservation, tenant/applicant association, access policy, commercial checks and defined release/export |
| Billing ledger | Atomic reservations, settlement, refunds/reconciliation and audit trail |
| Operator console | Least-privilege access, human checkpoints, clear restricted states and auditable overrides |

These are target integration points, not a claim that every service is implemented today. Preserve the current milestone order and introduce each capability when its owning workflow/platform milestone is active.

---

## Decision summary

- Prove and improve the Travel workflow value chain before building a comprehensive enterprise governance surface.
- Keep minimum security, consent, tenant isolation and audit controls mandatory from the pilot.
- Make Alamia-managed infrastructure and policy enforcement reusable across verticals.
- Keep tenant customization bounded by platform policy.
- Enforce commercial entitlements at protected service boundaries, with fair data-access and release rules.
- Reuse mature OSS for generic infrastructure; build only Alamia-specific integration and differentiation.
