# Implementation Roadmap & Milestone Status

**Last Updated:** 2026-12-01  
**Session Handoff Index:** [HANDOFF-INDEX.md](./HANDOFF-INDEX.md)  
**Core Lifecycle Proof Goal:**  
> *Can an operator record a real browser workflow, can Alamia reconstruct it accurately into a validated `WorkflowSpec`, and can a Python execution engine consume that specification across multiple portals?*  
> **STATUS: PROVEN LIVE** across **VFS Global Japan**, **VFS Global Austria**, **VFS Global Hungary (Estonia/Lithuania)**, and **VFS Global Netherlands** (plus GVC Greece baseline).

---

## Milestone Sequence

| Priority | Milestone | Branch | Scope & Key Deliverables | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P0** | **Repository Foundation & Skills** | `feat/repository-foundation` (merged) | Monorepo layout, Git hygiene rules, 5 ADRs, `DiscoveryPackage` & `WorkflowSpec` schemas, Alamia Skills (`product-engineering` + `automation-platform` = 32 skills). | **DONE** |
| **P0** | **All 6 Core Contracts + Python SDK** | `feat/contracts-v1` (merged) | `AutomationDomain`, `PortalContext`, `ExecutionTask`, `WorkerContract` Draft 2020-12 JSON Schemas, fixtures, `packages/sdk-python`, 20/20 contract & domain-neutrality tests. | **DONE** |
| **P0–P1** | **Discovery Studio MV3 Extension + Analyzer** | `feat/discovery-extension-mvp` (merged) | Chrome MV3 extension (`chrome.debugger` CDP, multi-tab follow, `allFrames: true`, auto-checkpoint detection, exact `/master/*` catalog + countdown capture, fail-closed Zero-PII redaction) + PortalMind-adapted analyzer + staff zip. | **DONE** |
| **P1** | **Multi-Country VFS Captures & Playbooks** | `main` | Verified captures, verbatim route catalogs, and playbooks for **VFS Japan (`vfs-pk-jp`)**, **VFS Austria (`vfs-pk-at`)**, **VFS Hungary/EE/LT (`vfs-pk-hu`)**, and **VFS Netherlands (`vfs-pk-nl`)**. | **DONE** |
| **P2–P3** | **Python Execution Engine, State-Machine Booker & Operator Console** | `main` | Generic `AutomationAdapter`, `AdapterRegistry`, `PortalContext`, `CompositeOtpResolver`, Policy-Bounded Screen State Machine `VFSUiBooker` (drift telemetry & `UNMAPPED_REQUIRED_FIELD` guard), `BookingOrchestrator` + Multi-Center Fallbacks + `PortalCircuitBreaker`, encrypted `AccountPoolStore`, and local FastAPI Operator Console (`127.0.0.1:8088`). | **DONE (Live-Verified)** |
| **P5.1** | **3-Layer Appointment Path Coverage** | `main` | Catalog → Valid Appointment Paths (`E2E_VERIFIED`, `WORKFLOW_CAPTURED`, `SELECTION_VERIFIED`, `CATALOG_OBSERVED`, `PENDING`) → Workflow Variants enforced by `validate_route_coverage.py` & `PATH_NOT_VERIFIED` guard. **6/31** paths bookable; expanding Islamabad Japan first, then other centers/countries. | **IN PROGRESS** |
| **P3.5 + P4-Lite** | **Japan Pilot Launch (KamalExpress) & Laravel 13 Control Plane MVP** | *Active* | Clone `Alamia-SaaS-Platform-Starter` into `apps/control-plane` (Laravel 13 + Filament 5 + PWA): server-side **Intake + Execution Quota Gating** (KamalExpress `N` bookings per country), dedicated **Email+SMS OTP Webhook** (VFS `Website:` URL parsing + per-email anti-throttle lock), **Live Browser Country Playbooks** (`/playbooks/{route_code}`), and **N-account Japan isolation** in the local Operator Console (`vfs-pk-jp` Islamabad first). | **ACTIVE PRIORITY** |
| **P3.5 Phase B** | **VPS Cloud Execution Rollout (Zero Morning Ritual)** | *Planned* | Dockerized Python Execution Engine + isolated Chromium (`Xvfb` + `noVNC` HITL fallback) + residential proxies pulling leases from `apps/control-plane`. | **PLANNED** |
| **P3.6** | **Country-by-Country VFS Rollout** | *Planned* | Repeatable rollout pipeline: verify paths → sync playbook to Control Plane → enable tenant quota for `vfs-pk-nl`, `vfs-pk-hu`, `vfs-pk-at`, and new high-demand VFS countries. | **PLANNED** |
| **P3.7** | **Spain / Italy (BLS) + Remote Selfie / Liveness Handoff** | *Research* | Engineering research & HITL session-sharing design for portals requiring live applicant selfie/liveness capture when the client is remote. | **PLANNED (R&D)** |
| **P4 Full** | **Commercial B2B + B2C SaaS, Catch-All Email & Escrow Auto-Checkout** | *Planned* | Full self-serve B2B + B2C multi-tenant SaaS: **Catch-All Custom Domain Email** OTP scaling (`1,000+` clients), **Minimum Required Balance / Escrow Intake Gating** (`Upstream Portal Fee + Platform Fee`, deducted strictly on successful booking payment), Redis/Reverb <100ms OTP push, and PCI-safe capped virtual card auto-checkout ([payment-approval-roadmap.md](./payment-approval-roadmap.md)). | **PLANNED** |
| **P5** | **TravelDocs USA Discovery & Adapter** | *Future* | Deferred until traction on VFS/Schengen routes. Capture TravelDocs USA over residential proxy via Discovery Studio and author independent `traveldocs` adapter. | **FUTURE ROADMAP** |
