# Unit Economics, Infrastructure Costs & Pricing Model

**Last Updated:** 2026-11-27  
**Purpose:** Grounded cost, pricing, and profitability model for **Alamia Multiportal Automation SaaS** across **B2B (Travel Agencies)** and **B2C (Direct End Users)** to support investment and go-to-market decisions.

---

## 1. Infrastructure Cost Breakdown by Phase

### Phase A — Local Pilot (`P3.5` Verification)
| Line Item | Provider / Setup | Est. Monthly Cost |
| :--- | :--- | ---: |
| Execution Engine & Operator Console | Local workstation | \$0 |
| Audible Alarm + Desktop Notifications | Built-in Browser Web Audio / Notification API | \$0 |
| WhatsApp Alerts (Self-hosted / Meta) | Baileys / Evolution API (local) or Meta Cloud API | \$0 – \$2 |
| Automated Voice Calls (optional) | Twilio Voice (~\$1.15/mo number + ~\$0.02–\$0.05/call) | \$0 – \$5 |
| VFS PK Proxy | Office ISP IP | \$0 |
| **Phase A Total** | | **\$0 – \$7 / mo** |

---

### Phase B — VPS Cloud Deployment (1–3 Agencies, 24/7 Cloud)
| Line Item | Provider / Setup | Est. Monthly Cost |
| :--- | :--- | ---: |
| Worker + Console VPS (4 vCPU, 8 GB RAM) | Hetzner (~\$15–\$20) or DigitalOcean/Vultr (~\$40–\$48) | \$15 – \$48 |
| Residential Proxies (PK / target country IPs) | Pay-per-GB (~\$3–\$8/GB; API polling uses ~2–5 GB/mo/agency) | \$15 – \$40 |
| WhatsApp Gateway (Self-hosted or Meta Cloud) | Evolution API / WAHA on VPS (\$0) or Meta Utility templates (~\$0.01–\$0.03/msg) | \$0 – \$5 |
| Automated Voice Calls (urgent payment alerts) | Twilio Voice (optional) | \$2 – \$10 |
| OTP Webhook (`keportal.alamiaconnect.com`) | Already hosted | \$0 |
| **Phase B Total** | | **\$32 – \$103 / mo** |

---

### Phase C — Full Multi-Tenant SaaS (`P4` Laravel 13 + B2B + B2C + PCI Auto-Payment)
| Line Item | Provider / Setup | Est. Monthly Cost |
| :--- | :--- | ---: |
| Laravel 13 Control Plane + PostgreSQL + Redis | Dedicated VPS | \$25 – \$60 |
| Worker VPS Nodes (per ~8–10 active browser tabs) | Dockerized Chromium + Xvfb + noVNC | \$20 – \$50 / node |
| Residential Proxies | Scales with active routes/tenants (~2–5 GB per active route/mo) | \$40 – \$120 |
| WhatsApp Messaging | Meta WhatsApp Cloud API (recommended for B2C compliance) | \$5 – \$25 |
| Automated Voice Calls (optional high-priority) | Twilio Voice | \$5 – \$15 |
| **PCI-Safe Card Custody** | | |
| ↳ *Option A: PCI Vault (agency/user capped card)* | Basis Theory / Evervault (Free starter tier -> paid at scale) | \$0 starter -> \$99 – \$250 |
| ↳ *Option B: Virtual Card Issuer API* | Stripe Issuing / Marqeta (requires US/UK/EU entity; ~\$0.10/card) | Usage-based |
| **Phase C Total (Launch -> Scaled)** | | **\$95 – \$200 / mo** *(launch)* -> **\$250 – \$450 / mo** *(scaled)* |

---

## 2. WhatsApp Gateway Options (Self-Hosted vs. Meta Compliant)

| Approach | Monthly Cost | Ban / Compliance Risk | Best Use Case |
| :--- | :--- | :--- | :--- |
| **Self-Hosted Baileys / Evolution API / WAHA** (Docker on your VPS) | **\$0** (runs on existing VPS + dedicated SIM) | **Medium–High** if sending unsolicited/high-volume messages (unofficial WhatsApp Web protocol) | **Internal / B2B agency alerts** (low volume: 5–30 alerts/day to known agency staff numbers) |
| **Meta WhatsApp Cloud API** (Official, direct via Meta) | **\$0 platform fee** + ~\$0.01–\$0.03 per utility message (Pakistan/global); user-initiated 24h replies are **free** | **Zero** (100% official & compliant) | **B2C end users & multi-tenant SaaS** (booking confirmations, OTP prompts, payment alerts) |

**Recommended Hybrid:**
- Start with **Meta WhatsApp Cloud API** directly (no Twilio markup, no middleman fee, pennies per alert) OR self-hosted **Evolution API (Baileys)** strictly for internal operator alerts during `P3.5`.
- Use **Meta WhatsApp Cloud API** for all **B2C end-user** messaging in `P4` so your official brand number is never banned.

---

## 3. Pricing Strategy: Pay-Per-Appointment (B2B Agencies + B2C End Users)

Charging **per confirmed appointment** (instead of a rigid monthly subscription) removes friction for both agencies and individual applicants, because they only pay when a real slot is secured.

### A. B2C — Direct End Users (Individual Visa Applicants)
| Portal / Visa Tier | Suggested Fee (USD) | Approx. PKR Equivalent | Notes |
| :--- | :---: | :---: | :--- |
| Standard VFS (e.g., Japan, Netherlands, Austria) | **\$25 – \$35** | PKR 7,000 – 9,800 | Much cheaper than gray-market agents (often PKR 25,000–60,000+) |
| High-Scarcity / Complex (e.g., Greece GVC, Schengen peak, USA) | **\$40 – \$60** | PKR 11,000 – 17,000 | Higher polling duration & proxy burn |

*B2C Payment Protection:* Collect a small refundable deposit or pre-authorization hold upfront (e.g., \$10–\$20) or full fee held in escrow, refunded automatically if no slot is secured within the user's deadline.

### B. B2B — Travel Agencies (Volume-Discounted Pay-Per-Appointment)
Agencies get lower per-booking rates than B2C so they retain healthy retail margin with their own clients:

| Monthly Volume Tier | Agency Rate / Confirmed Booking | Discount vs. Base |
| :--- | :---: | :---: |
| **Starter (1 – 10 bookings / mo)** | **\$20** (~PKR 5,600) | Base B2B rate |
| **Growth (11 – 30 bookings / mo)** | **\$17** (~PKR 4,750) | 15% off |
| **High Volume (31 – 75 bookings / mo)** | **\$14** (~PKR 3,900) | 30% off |
| **Enterprise (75+ bookings / mo)** | **\$12** (~PKR 3,350) | 40% off |

*Anti-Abuse Guardrail for Pay-Per-Appointment:* To prevent agencies from dumping 100 low-intent leads that burn residential proxy bandwidth indefinitely, cap **active concurrent monitored clients per agency** (e.g., up to 15 concurrent active queue entries free; extra slots require a small refundable credit balance).

---

## 4. Realistic Monthly Financial Projections (Decision Guide)

Assuming **Phase C SaaS infrastructure** (VPS + proxies + Meta WhatsApp + PCI Vault) and **blended average revenue of ~\$20/booking** (mix of B2B volume tiers + B2C):

| Scenario | Monthly Bookings | Gross Revenue | Est. Infra + API Cost | **Net Operating Profit (Before Dev Time)** | Gross Margin |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Break-Even (Pilot)** | 5 bookings (1 agency) | \$100 | ~\$65 (Phase B VPS) | **+\$35 / mo** | ~35% |
| **Conservative (Early Launch)** | 30 bookings (2 agencies + 5 B2C) | \$625 | ~\$120 | **+\$505 / mo** | ~81% |
| **Moderate (Traction)** | 100 bookings (4 agencies + 25 B2C) | \$2,050 | ~\$220 | **+\$1,830 / mo** | ~89% |
| **Growth (Scaled Multi-Portal)** | 300 bookings (10 agencies + 80 B2C) | \$5,800 | ~\$450 | **+\$5,350 / mo** | ~92% |

---

## 5. Honest Operational Risks to Factor Into Your Decision

Before committing heavy `P4` engineering effort, weigh these four real-world costs (mostly **time**, not servers):

1. **Portal & WAF Maintenance Overhead:** VFS, GVC, and TravelDocs periodically change Angular selectors, Cloudflare rules, or API headers. Expect **2–6 hours/month** of ongoing adapter maintenance per active portal family. (Our shared `VFSAdapter` + Discovery Studio minimizes this significantly because 1 fix covers all VFS countries.)
2. **Idle Polling Bandwidth Cost:** In a pure pay-per-appointment model, if an embassy releases zero slots for 3 weeks, you still pay for VPS + proxy bandwidth while earning \$0 until slots drop. Client-driven deduplicated polling keeps this cost very low (~\$15–\$40/mo).
3. **B2C Support & Trust Burden:** B2C users ask far more support questions than agencies ("Why didn't I get a slot today?", "Can I change my date?", refund requests). **Recommendation:** Prove and monetize **B2B agencies first** (1 agency = 20–50 bookings/mo with 1 point of contact), then open **B2C self-serve** once the engine is battle-tested.
4. **Payment Gateway / Refund Friction (B2C):** Collecting online payments in Pakistan/internationally for B2C requires a merchant account (e.g., PayFast / Safepay / Stripe via US/UK LLC) with ~2.5%–3.5% processing fees.

---

## 6. Recommended Go/No-Go Validation Gate
- **Investment needed for `P3.5` (Local Pilot -> 1st Paid Bookings):** Low (1–2 focused sessions).
- **Success Gate before building full `P4` Laravel SaaS:** Deliver **5–10 real paid bookings** for KamalExpress across VFS Netherlands & VFS Japan. Once those prove real revenue and reliability, `P4` (VPS + Laravel 13 + B2B/B2C self-serve + PCI vault) is financially de-risked.
