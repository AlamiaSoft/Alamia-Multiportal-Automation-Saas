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

## 3. Pass-Through Portal Fees & Competitor Benchmarks (Grounded Research)

Our fee is **always separate from and added on top of** the official VFS Global / GVCW service fee and Embassy visa fee.

### A. Actual Pass-Through Portal Fees (Pakistan Routes)
| Country / Portal | Official Visa Fee (Embassy) | Portal Service Fee (VFS / GVCW) | Notes |
| :--- | :---: | :---: | :--- |
| **Japan (VFS Global PK)** | PKR 0 (Exempt for PK) | **PKR 3,500** (~USD \$12.50) | Paid online during appointment booking; optional VAS (courier/lounge) extra |
| **Austria (VFS Global PK)** | €90 (~PKR 28,890, Type C) | **~€37.50** (~USD \$40 / ~PKR 12,038) | Exchange rate updated daily by embassy |
| **Netherlands (VFS Global PK)** | €90 (~PKR 28,890, Type C) | **~PKR 7,718** (~USD \$27.50 / ~€24) | Inclusive of local VAT |
| **Greece (GVCW PK)** | €90 (~PKR 28,890, Type C) | **€30.00** (~USD \$32.50 / ~PKR 9,600) | ECB daily EUR/PKR rate |

*Important:* Whether the VFS/GVCW service fee is charged online at booking time (via the client/agency's dedicated card) or paid in cash at the center, it is a **100% pass-through cost** — Alamia's booking fee is charged **on top of** these portal fees.

### B. Real Market Competitor Pricing (On Top of VFS/Portal Fees)
| Competitor | Tier / Offering | Published Price (On Top of VFS Fee) | Model |
| :--- | :--- | :--- | :--- |
| **VisasBot** (`visabot.eu`) | Alerts Only / Auto-Booking | Alerts: ~PKR 5,500/mo (~\$20)<br>**Auto-Booking: ~PKR 17,000+ (~\$60+ / applicant)** | Per-applicant success fee |
| **Giraffe Visa** (`giraffevisa.com`) | Auto-Booking / Concierge | **Auto-Booking: £69 (~\$88)**<br>Concierge: £169 (~\$215) | Flat fee per booking |
| **Schengen Alert** (`schengenalert.com`) | WhatsApp Alerts Only (DIY) | £29 / 30 days (~\$37/mo) | Monthly pass (no auto-booking) |
| **Visa Slot** (`visa-slot.com`) | Telegram Alerts Only (DIY) | 150 AED (~\$40) / 10 days | Short pass (no auto-booking) |
| **Visard** (`visard.io`) | Auto-Booking | Route-tiered (typically \$80–\$150+) | Pay after success |

---

## 4. Alamia Pricing Strategy: Pay-Per-Appointment (B2B + B2C)

Charging **per confirmed appointment** (added on top of actual VFS/GVCW fees) removes subscription friction while undercutting global auto-booking competitors by **30%–50%**.

### A. B2C — Direct End Users (Alamia Fee + Pass-Through Portal Fee)
| Route Example | Pass-Through Portal Fee | **Alamia Auto-Booking Fee** | **Total Paid by End User (excl. Embassy Visa Fee)** | Competitor Comparison |
| :--- | :---: | :---: | :---: | :--- |
| **VFS Japan (PK)** | ~\$12.50 (PKR 3,500) | **\$35** (PKR 9,800) | **~\$47.50** (~PKR 13,300) | ~40% cheaper than VisasBot auto-booking |
| **VFS Netherlands (PK)** | ~\$27.50 (PKR 7,718) | **\$45** (PKR 12,600) | **~\$72.50** (~PKR 20,318) | Undercuts £69–£169 bots |
| **VFS Austria (PK)** | ~\$40.00 (€37.50) | **\$45** (PKR 12,600) | **~\$85.00** (~PKR 24,638) | Undercuts £69–£169 bots |
| **GVCW Greece / Scarce Schengen / USA** | ~\$32.50 (€30) | **\$60 – \$75** (PKR 16,800–21,000) | **~\$92.50 – \$107.50** | Competitive vs. \$88–\$215 bots & brokers |

*B2C Payment Protection:* Collect a refundable escrow deposit (or full Alamia fee held in escrow) upfront; refund automatically if no slot is secured before the applicant's deadline.

### B. B2B — Travel Agencies (Volume-Discounted Alamia Fee, On Top of Portal Fee)
Agencies pay actual VFS/GVCW fees directly via their own dedicated card + Alamia's wholesale per-booking fee:

| Monthly Volume Tier | Alamia B2B Fee / Confirmed Booking | Discount vs. Base |
| :--- | :---: | :---: |
| **Starter (1 – 10 bookings / mo)** | **\$25** (~PKR 7,000) | Base B2B rate |
| **Growth (11 – 30 bookings / mo)** | **\$20** (~PKR 5,600) | 20% off |
| **High Volume (31 – 75 bookings / mo)** | **\$16** (~PKR 4,500) | 36% off |
| **Enterprise (75+ bookings / mo)** | **\$13** (~PKR 3,650) | 48% off |

*Anti-Abuse Guardrail for Pay-Per-Appointment:* Cap **active concurrent monitored clients per agency** (e.g., up to 15 concurrent active queue entries included; extra concurrent slots require a small refundable credit balance) so idle leads don't burn residential proxy bandwidth indefinitely.

### C. Value-Based Route Scarcity Tiering (Real Street / Broker Market Anchor)
In Pakistan and similar high-demand markets, human bookers and agencies price appointments by **scarcity**, not by flat software cost (for example, **Greece GVCW Type D / Seasonal** appointments trade on the street for **PKR 80,000 – 300,000 / ~\$285 – \$1,070**). Pricing Alamia's fee by **Route Scarcity Tier** (on top of pass-through VFS/GVCW fees) captures fair value while still heavily undercutting human brokers:

| Scarcity Tier | Example Routes | Street / Human Booker Price | Alamia B2B Agency Fee | Alamia B2C Direct Fee |
| :--- | :--- | :---: | :---: | :---: |
| **Tier 1: Standard** | VFS Japan, VFS Netherlands, VFS Austria | PKR 15k – 45k (~\$55 – \$160) | **\$20 – \$35** (volume-discounted) | **\$35 – \$60** |
| **Tier 2: High-Scarcity** | Peak Schengen (Italy, Spain, France, Germany), USA | PKR 50k – 120k (~\$180 – \$430) | **\$50 – \$85** | **\$90 – \$150** |
| **Tier 3: Ultra-Scarce / Work** | **Greece GVCW (Type D / Seasonal)**, Italy Work | **PKR 80k – 300k (~\$285 – \$1,070)** | **\$80 – \$150** *(agency keeps 2x–6x retail margin)* | **\$150 – \$250** *(50%–75% cheaper than brokers)* |

*Impact on Unit Economics:* Adding even **10–15 Tier 3 (Greece/Work) bookings per month** at \$100–\$150/booking adds **\$1,000 – \$2,250/month** in nearly pure profit (infra cost remains under ~\$250–\$450/mo).

---

## 5. Realistic Monthly Financial Projections (Decision Guide)

Assuming **Alamia net revenue only** (excluding pass-through VFS/GVCW fees) with a **blended average of ~\$28/booking** (mix of B2B volume tiers at \$16–\$25 + B2C at \$35–\$60):

| Scenario | Monthly Bookings | Alamia Gross Revenue | Est. Infra + API Cost | **Net Operating Profit (Before Dev Time)** | Gross Margin |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Break-Even (1 Agency Pilot)** | 3 bookings | \$75 | ~\$65 (Phase B VPS) | **+\$10 / mo** | ~13% |
| **Conservative (Early Launch)** | 30 bookings (20 B2B + 10 B2C) | \$850 | ~\$120 | **+\$730 / mo** | ~86% |
| **Moderate (Traction)** | 100 bookings (70 B2B + 30 B2C) | \$2,750 | ~\$220 | **+\$2,530 / mo** | ~92% |
| **Growth (Scaled Multi-Portal)** | 300 bookings (200 B2B + 100 B2C) | \$7,800 | ~\$450 | **+\$7,350 / mo** | ~94% |

---

## 6. Honest Operational Risks to Factor Into Your Decision

Before committing heavy `P4` engineering effort, weigh these four real-world costs (mostly **time**, not servers):

1. **Portal & WAF Maintenance Overhead:** VFS, GVC, and TravelDocs periodically change Angular selectors, Cloudflare rules, or API headers. Expect **2–6 hours/month** of ongoing adapter maintenance per active portal family. (Our shared `VFSAdapter` + Discovery Studio minimizes this significantly because 1 fix covers all VFS countries.)
2. **Idle Polling Bandwidth Cost:** In a pure pay-per-appointment model, if an embassy releases zero slots for 3 weeks, you still pay for VPS + proxy bandwidth while earning \$0 until slots drop. Client-driven deduplicated polling keeps this cost very low (~\$15–\$40/mo).
3. **B2C Support & Trust Burden:** B2C users ask far more support questions than agencies ("Why didn't I get a slot today?", "Can I change my date?", refund requests). **Recommendation:** Prove and monetize **B2B agencies first** (1 agency = 20–50 bookings/mo with 1 point of contact), then open **B2C self-serve** once the engine is battle-tested.
4. **Payment Gateway / Refund Friction (B2C):** Collecting online payments in Pakistan/internationally for B2C requires a merchant account (e.g., PayFast / Safepay / Stripe via US/UK LLC) with ~2.5%–3.5% processing fees.

---

## 7. Recommended Go/No-Go Validation Gate
- **Investment needed for `P3.5` (Local Pilot -> 1st Paid Bookings):** Low (1–2 focused sessions).
- **Success Gate before building full `P4` Laravel SaaS:** Deliver **5–10 real paid bookings** for KamalExpress across VFS Netherlands & VFS Japan. Once those prove real revenue and reliability, `P4` (VPS + Laravel 13 + B2B/B2C self-serve + PCI vault) is financially de-risked.
