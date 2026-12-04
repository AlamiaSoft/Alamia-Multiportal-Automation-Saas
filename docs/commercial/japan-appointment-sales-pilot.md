# Japan Appointment Acquisition — Commercial Pilot Playbook

**Status:** Proposed commercial pilot; engineering capabilities are evidenced in repository records, but demand, pricing, service levels and commercial permissions remain to be validated.  
**Scope:** Japan VFS appointment acquisition for Pakistan-origin applicants, covering Long-Stay and Short-Stay workflows.  
**Owner:** Alamia-managed service/pilot workstream. This document does not grant any agency, operator or pilot customer ownership of Alamia automation IP.  
**Last updated:** 2026-12-04

## 1. Executive decision

Launch a small, manually supervised appointment-acquisition fulfilment service, not a self-serve SaaS launch.

- **Primary channel:** B2B fulfilment for travel agencies and visa consultants with existing applicant demand.
- **Secondary channel:** A tightly controlled direct-applicant pilot.
- **Initial products:** Japan Long-Stay and Short-Stay, only for exact route/category combinations currently verified.
- **Current completion boundary:** Automation has been tested through the appointment workflow to the payment checkpoint. A human operator currently reviews and completes payment. Do not advertise fully automated, paid, or guaranteed end-to-end booking.
- **Commercial proof sought:** Paid demand, confirmed appointment outcomes, manageable human effort, repeat agency orders and positive contribution margin.

Keep the first pilot small enough to supervise every applicant and payment handoff. Do not build more platform surface before proving customers will pay.

## 2. Capability truth: verified vs. unverified

### Evidence-backed engineering capability

Repository engineering records report:
- VFS Japan Long-Stay workflow capture and Short-Stay live end-to-end workflow testing.
- A live-verified Python execution engine, operator console, booking orchestration and account isolation work.
- A payment checkpoint where the worker stops before payment and passes the request reference/live session to an operator.
- Route/path coverage states distinguishing E2E_VERIFIED, WORKFLOW_CAPTURED, SELECTION_VERIFIED, CATALOG_OBSERVED and PENDING; the roadmap reports only 6 of 31 paths bookable at its last update.

References: [Implementation roadmap](../architecture/roadmap.md), [payment approval roadmap](../architecture/payment-approval-roadmap.md), [session handoff index](../architecture/HANDOFF-INDEX.md).

### Not established by engineering evidence

These must not be represented as proven until checked:
- Current live slot availability, frequency or time-to-appointment.
- Availability/bookability for every Japan center, category, subcategory or applicant profile.
- Guaranteed appointment, visa approval, processing time or successful payment.
- Current provider permissions for automated access or commercial third-party appointment acquisition.
- Tested commercial SLA, refund policy, support capacity, acquisition channel or willingness to pay.
- Actual per-booking human time, failure rate, gross margin or customer acquisition cost.

**Launch gate:** Before accepting an order, check the exact route, center and appointment category against current route-coverage data. If the status is not explicitly E2E_VERIFIED or otherwise approved for that operation, do not sell it as executable.

## 3. Target segments and positioning

### Primary: travel agencies and visa consultants

Ideal first customers:
- Small and mid-sized agencies serving Pakistan-based applicants to Japan.
- Agencies with repeat Japan enquiries but limited staff capacity for appointment monitoring and portal operations.
- Consultants able to validate applicant documentation and communicate with applicants, while Alamia provides appointment workflow fulfilment.

Value proposition: **additional appointment-operations capacity without the agency building or maintaining its own automation.**

Start with 3–5 agencies for discovery conversations and aim to secure 1–2 paid pilot partners. These are experiment targets, not existing commitments.

### Secondary: direct applicants

Accept a limited number only after identity and authority are verified, scope/fees/payment handoff are explained, no-guarantee terms are accepted, and secure intake is available. Do not compete on promises of visa approval or guaranteed appointment dates.

## 4. Service packages to test

Keep the initial offer simple. Avoid a complex subscription or SaaS pricing menu.

| Package | Buyer | Included | Excluded |
|---|---|---|---|
| Agency fulfilment — Long-Stay | Agency | Intake validation, verified-route execution attempts, status updates, payment handoff | Visa advice/approval; document preparation unless separately contracted |
| Agency fulfilment — Short-Stay | Agency | Same boundary, using verified Short-Stay route | Same exclusions |
| Direct applicant pilot | Applicant | Guided intake, route check, supervised execution and payment handoff | Guaranteed slot, visa outcome or unattended payment |

Each order must specify route/category, applicant count, search window/deadline, success definition, no-slot handling, upstream fee responsibility, and service-fee refund/cancellation terms.

Keep official/provider charges itemized separately. Verify amount and currency at the actual payment checkpoint; do not hide pass-through charges in the service fee.

## 5. Customer journey and operating procedure

1. **Lead qualification:** Confirm agency/applicant identity, route, demand volume, timing and authority to act.
2. **Quote and terms:** Issue written scope, fee, no-guarantee statement, cancellation/refund terms, data notice and payment responsibility.
3. **Secure intake:** Collect only required applicant fields/documents through an approved secure channel. Do not accept identity documents in public chat groups.
4. **Validation:** Check completeness, consistency, consent/authority, route/category and portal account readiness.
5. **Route eligibility:** Verify exact Japan route, center and appointment path against current route coverage. Record status and evidence date.
6. **Queue and execute:** Create the case, enforce account/quota limits, and run the approved workflow. Respect provider rate limits, access rules and portal controls.
7. **Slot/request checkpoint:** Record slot details and portal request/reference identifier. Revalidate applicant and requested category.
8. **Human payment handoff:** Stop automation at the payment checkpoint. Alert the authorized operator with case ID, portal reference, amount/currency shown by the portal, displayed expiry/deadline and secure session handoff instructions. Do not send card data or sensitive applicant data in ordinary notifications.
9. **Human verification/payment:** Operator independently verifies applicant, route, amount, currency and deadline; obtains required client/agency authorization; completes payment manually; checks portal response and receipt.
10. **Close and reconcile:** Mark BOOKED only after reliable portal confirmation/receipt. Otherwise use precise states such as AWAITING_PAYMENT, PAYMENT_FAILED, EXPIRED, NO_SLOT, CANCELLED or NEEDS_REVIEW.
11. **Customer delivery:** Send approved status update and confirmation evidence to the authorized recipient. Record recipient and delivery time.
12. **Post-case review:** Record outcome, elapsed time, human minutes, exceptions, direct costs and customer feedback.

A slot selection, request reference or payment page is not a completed appointment.

## 6. Intake checklist and qualification rules

Minimum intake record, collected through secure access-controlled tooling:
- Agency/customer legal or trading name and verified contact.
- Named person authorizing the service.
- Applicant name and minimum portal-required identity fields.
- Applicant's explicit consent/authority for agency and operator to process data and perform appointment actions.
- Passport details only where required by the portal; never put them in Git, logs or analytics.
- Japan route: Long-Stay or Short-Stay; exact appointment category/subcategory.
- Requested center(s), date constraints and flexibility.
- Portal account ownership/control and approved OTP contact path.
- Applicant availability for time-sensitive questions.
- Agreed fee, upstream fee responsibility, cancellation terms and service deadline.

**Accept** only if the route is verified for the requested path, applicant authority is clear, required data is complete, account/OTP path is usable, and customer accepts the service boundary.

**Pause/reject** where data conflicts, consent is absent, account ownership is unclear, route is unverified, the applicant requests circumvention or false information, or the action violates provider rules.

## 7. Human payment handoff controls

For the pilot, keep payment fully human-operated.

Required handoff payload:
- Internal case ID and agency/tenant.
- Applicant identifier in masked form.
- Route, center, category and slot details.
- Portal request/reference number.
- Exact amount and currency displayed by the portal, captured at handoff.
- Payment deadline/expiry if supplied by the portal.
- Secure operator session pointer; no credentials or card data in notifications.
- Client/agency authorization evidence and operator identity.

Operator checklist:
- Reconfirm correct applicant and request reference.
- Re-read amount/currency from the live portal, not a stale notification.
- Confirm customer authorization and understanding of pass-through fee.
- Check for duplicate payment/booking before submitting.
- Pay only through the provider's official flow.
- Verify confirmation/receipt; capture evidence securely.
- Escalate ambiguity, changed amount, expired slot, duplicate state or unexpected payment page; never guess.

## 8. Customer communication and evidence

Use explicit statuses:

RECEIVED → NEEDS_INFORMATION → QUALIFIED → QUEUED → SEARCHING → SLOT_FOUND → AWAITING_HUMAN_PAYMENT → BOOKED

Alternative exception states: NO_SLOT, EXPIRED, PAYMENT_FAILED, CANCELLED, REJECTED, NEEDS_REVIEW.

Send updates at intake acceptance, material status changes, payment handoff, completion and exception/closure. Avoid noisy messages for every poll.

Completion evidence should include, where available, official portal confirmation/receipt, appointment date/time/center/category, portal reference/confirmation number, verification timestamp, and secure delivery record.

Never fabricate evidence or label an appointment booked without verified portal confirmation.

## 9. Pricing hypotheses and unit economics

No validated price is available yet. Run a paid pricing experiment rather than inventing a market rate.

Test:
- **Per-applicant case fee:** fixed service fee for one applicant and one defined route/search window.
- **Agency volume tier:** discounted per-case fee only after a minimum committed monthly volume is demonstrated.

Itemize upstream portal fees and third-party charges separately. Avoid a pure success-fee promise until contract terms, provider rules, slot scarcity and refund liability are understood. If testing a success-linked component, define success precisely; never charge for visa approval.

Track contribution margin per completed case:

**Collected service revenue − payment processing cost − operator labour − allocated infrastructure/proxy cost − support/refund cost − sales acquisition cost**

Track quote acceptance by price point, revenue per qualified case/booked appointment, operator minutes per case/payment handoff, no-slot/expired/failed/refund rates, repeat-order rate and agency concentration.

Set a minimum acceptable contribution margin and maximum operator minutes per case before scaling. Do not scale on gross revenue alone.

## 10. Initial 14-day sales experiment

**Target:** 3–5 qualified agencies contacted, 3 discovery calls, 1–2 paid pilot partners, and a small capped batch of cases. These are proposed targets, not forecasts.

**Days 1–2**
- Prepare one-page service sheet, agency intake checklist, sample status report and written terms.
- Verify exact Long-Stay and Short-Stay route coverage and payment handoff procedure.
- Establish secure intake channel and named primary/backup payment operators.

**Days 3–6**
- Build prospect list from existing professional relationships, travel-agent directories and relevant industry networks.
- Contact 3–5 agencies with a short demonstration and honest payment-handoff boundary.
- Ask about monthly Japan applicant volume, current process, staff effort, failure points, acceptable turnaround and buying authority.

**Days 7–10**
- Offer a limited paid pilot to qualified agencies.
- Process only cases passing intake and route gates.
- Record every stage timestamp, intervention and direct cost.

**Days 11–14**
- Review conversion, appointment outcomes, human effort, margin and feedback.
- Decide whether to continue, change pricing/scope, narrow route coverage or pause.

Suggested outreach:

> We are piloting a supervised Japan appointment-acquisition service for travel agencies, covering verified Long-Stay and Short-Stay appointment workflows. Your team retains the applicant relationship; we handle the appointment workflow and hand the case to an operator for the official payment step. We are onboarding a small number of agencies for a paid pilot. Would a short workflow demonstration and discussion of your monthly Japan case volume be useful?

Do not imply outreach has already happened or that any agency has agreed.

## 11. Pilot KPI dashboard

Measure by route and agency; report weekly.

| Metric | Definition |
|---|---|
| Leads | Distinct agencies/direct applicants entering funnel |
| Qualified leads | Leads meeting buyer, route and operational fit |
| Paid pilot customers | Customers with accepted terms and service payment, if applicable |
| Applicants received | Individual applicant cases submitted |
| Qualified applicants | Cases passing intake and consent checks |
| Active searches | Cases currently executing/monitoring |
| Slots found | Suitable slot found and validated for applicant |
| Payment handoffs | Cases stopped at payment checkpoint and assigned to operator |
| Completed bookings | Cases with verified portal payment and confirmation |
| No-slot / expired / failed | Explicit exception outcomes |
| Conversion | Qualified applicant → booked appointment |
| Revenue | Service revenue, separate from pass-through fees |
| Contribution margin | Revenue less direct delivery costs |
| Human intervention | Number and minutes of operator interventions per case |
| Time to outcome | Intake-to-booking or intake-to-closure elapsed time |
| Repeat rate | Agencies placing another paid order |

Do not optimize raw slot-found count. The commercial outcome is a correctly confirmed appointment with acceptable cost and effort.

## 12. Risk, policy and data safeguards

- **Provider terms/access rules:** Review current VFS/provider terms and applicable law before commercial operation. Do not bypass CAPTCHA, queues, access controls, rate limits, anti-bot restrictions or other safeguards. Stop if provider rules disallow intended automated/commercial activity; seek written permission or redesign the workflow.
- **No guarantee:** Appointment inventory is controlled by the provider. Do not promise availability, a date, visa issuance or approval.
- **Applicant authority:** Obtain clear consent and agency authority before account access, OTP handling, data processing or appointment actions.
- **Data minimization:** Collect only necessary data; restrict access by role; encrypt in transit and at rest; define retention/deletion; securely deliver documents.
- **Secrets/logs:** No passports, credentials, OTPs, cookies, session tokens, payment data or raw HAR in Git, analytics, chat notifications or application logs. Follow repository zero-PII and sanitized-fixture rules.
- **Payment:** Human operator only during this pilot. Never store raw card PAN/CVV in application database or logs. Separate official portal charges from service fees and reconcile receipts.
- **Resilience:** Protect portal accounts from throttling/lockout; enforce per-account concurrency and safe retry limits; stop on unknown states rather than guessing.
- **Customer protection:** Publish cancellation, refund, complaint and data-deletion procedures. Do not withhold applicant documents as leverage for disputed service fees.
- **Commercial separation:** A pilot customer's access does not transfer ownership of automation, route research, adapters or platform IP.

## 13. Phased roadmap for client-authorized payment automation

### Phase 0 — Current pilot: supervised payment
- Automation stops at payment checkpoint.
- Human operator validates amount, currency, applicant and request reference.
- Client/agency authorization is recorded before payment.
- Receipt and booking confirmation are verified manually.

### Phase 1 — Approval workflow
- Present a signed, time-limited approval request with applicant, provider, route, reference, amount, currency and expiry.
- Require explicit approve/reject by an authorized user.
- Bind approval to one request reference and exact amount/currency.
- Expire approval if amount, request, applicant or payment destination changes.
- Keep operator fallback and immutable audit events.

### Phase 2 — Scoped payment instrument integration
- Evaluate a compliant issuer or PCI-DSS vault; never store PAN/CVV in Alamia's database.
- Prefer single-use, merchant-restricted, exact-amount virtual card credentials where supported.
- Enforce per-transaction, per-applicant, per-day and agency-level caps; currency allowlist; expiry; idempotency; duplicate detection; velocity limits.
- Retrieve ephemeral credentials only in memory; exclude them from logs, screenshots and recordings.
- Treat 3-D Secure/issuer challenges as a separate authorization checkpoint; do not bypass them.

### Phase 3 — Opt-in preauthorization
- Proceed only after legal, provider and issuer review.
- Record who authorized it, scope, maximum amount, currency, merchant/provider, permitted route, validity period and revocation mechanism.
- Default to approval-per-transaction. Any unattended mode must be separately and explicitly enabled, narrowly scoped and immediately revocable.
- Never interpret a general capped card or stored token as consent for all future payments.
- Test reconciliation, refunds, disputes and incident response before production.

## 14. Launch gates and unresolved inputs

Do not open paid intake until these are assigned and verified:

1. **Commercial owner/contracting entity:** Who invoices agencies/applicants and bears service/refund liability?
2. **Provider-policy review:** Is the proposed workflow and commercial use permitted for the exact portal/provider?
3. **Route coverage snapshot:** Which Long-Stay and Short-Stay categories/centers are executable today, with evidence date and exclusions?
4. **Human operations:** Named primary/backup payment operators, working hours, escalation path and maximum concurrent cases.
5. **Pricing and terms:** Approved pilot fee, upstream-fee treatment, cancellation/refund policy and customer agreement.
6. **Secure intake/retention:** Approved data channel, access controls, retention/deletion schedule and privacy notice.
7. **Customer support:** Response window, complaint handling and status communication.
8. **Measurement:** Case timestamps, operator time and cost capture from the first paid case.

**Immediate next actions:** (a) produce current Japan route-coverage snapshot; (b) approve one-page agency offer and pilot terms; (c) identify 3–5 agency prospects; (d) name payment operator and backup; (e) run first paid cases under direct supervision.

## 15. Decision rule after the pilot

Continue only if:
1. At least one agency pays and places repeat or credible follow-on demand.
2. Appointment outcomes and customer experience meet the agreed service definition without policy circumvention.
3. Contribution margin is positive after counting actual human labour, support and infrastructure.

If demand exists but human effort destroys margin, improve workflow or narrow service scope before scaling. If provider rules do not permit intended automation, do not commercialize that route as automated fulfilment.
