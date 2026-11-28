# Implementation Roadmap & Milestone Status

**Last Updated:** 2026-11-27  
**Core Lifecycle Proof Goal:**  
> *Can an operator record a real browser workflow, can Alamia reconstruct it accurately into a validated `WorkflowSpec`, and can a Python execution engine consume that specification across multiple portals?*  
> **STATUS: PROVEN LIVE** across **VFS Global Austria** and **VFS Global Japan** (plus VFS Netherlands discovery & GVC Greece baseline)!

---

## Milestone Sequence

| Priority | Milestone | Branch | Scope & Key Deliverables | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P0** | **Repository Foundation & Skills** | `feat/repository-foundation` (merged) | Monorepo layout, Git hygiene rules, 5 ADRs, `DiscoveryPackage` & `WorkflowSpec` schemas, Alamia Skills (`product-engineering` + `automation-platform` = 32 skills). | **DONE** |
| **P0** | **All 6 Core Contracts + Python SDK** | `feat/contracts-v1` (merged) | `AutomationDomain`, `PortalContext`, `ExecutionTask`, `WorkerContract` Draft 2020-12 JSON Schemas, fixtures, `packages/sdk-python`, 20/20 contract & domain-neutrality tests. | **DONE** |
| **P0–P1** | **Discovery Studio MV3 Extension + Analyzer** | `feat/discovery-extension-mvp` (merged) | Chrome MV3 extension (`chrome.debugger` CDP, multi-tab follow, `allFrames: true`, auto-checkpoint detection, on-page Pause/Resume/Stop, fail-closed redaction) + PortalMind-adapted graph/auth/dataflow analyzer + `alamia-discovery-studio-v0.1.0.zip` staff package. | **DONE** |
| **P1** | **Multi-Country VFS Captures** | `main` | Real end-to-end captures & sanitized `WorkflowSpec` + analysis reports for **VFS Japan (`vfs-pk-jp`)**, **VFS Austria (`vfs-pk-at`)**, and **VFS Netherlands (`vfs-pk-nl`)**. | **DONE** |
| **P2–P3** | **Python Execution Engine & Operator Console** | `feat/python-execution-engine`, `feat/vfs-runner-cli`, `feat/operator-web-console` (all merged) | `AutomationAdapter`, `AdapterRegistry`, `PortalContext`, pluggable `OtpProvider` (Webhook + IMAP + Manual HITL), shared `VFSAdapter` + `GVCAdapter`, `LiveBrowserSession` + `PlaywrightFetchHttpClient`, `run_portal.py` CLI, and local FastAPI **Alamia Operator Console** (`http://127.0.0.1:8088`). **Live-verified on VFS Austria & VFS Japan.** | **DONE (v1 Live-Verified)** |
| **P3.5** | **VFS Netherlands & Japan — Client Queue, Smart Poller & Live Booking** | *Active* | Local-first -> VPS rollout (`docs/architecture/p3.5-client-queue-and-deployment-plan.md`): persistent SQLite client queue, client-driven deduplicated poller with jitter, `401` session refresh, multi-tab isolation, audible/WhatsApp/voice alerts, live `keportal.alamiaconnect.com/api/otp/webhook` integration, and live VFS Netherlands + Japan booking verification with real client CSV. | **ACTIVE PRIORITY** |
| **P3.6** | **High-Demand VFS Expansion** | *Planned* | Add route configs & captures for additional high-demand VFS Global countries reusing the shared `VFSAdapter`. | **PLANNED** |
| **P3.7** | **Spain / Italy (BLS) + Remote Selfie / Liveness Handoff** | *Research* | Engineering research & HITL session-sharing design for portals requiring live applicant selfie/liveness capture when the client is remote (not physically in the agency office). | **PLANNED (R&D)** |
| **P4** | **Laravel 13 Control Plane & PCI-Safe Payments** | *Deferred* | Multi-tenant SaaS on PostgreSQL (B2B + B2C pay-per-appointment), PWA-ready frontend, REST + HMAC worker API, PCI-safe HITL & Pre-Authorized Capped Virtual Card payment automation (`docs/architecture/payment-approval-roadmap.md`). | **DEFERRED** |
| **P5** | **TravelDocs USA Discovery & Adapter** | *Future* | Deferred until reasonable traction on VFS/Schengen routes. Capture TravelDocs USA over residential proxy via Discovery Studio and author independent `traveldocs` adapter. | **FUTURE ROADMAP** |
