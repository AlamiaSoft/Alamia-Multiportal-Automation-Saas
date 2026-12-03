# Alamia Automation — Architecture Overview

**Status:** Implemented Foundation (Architecture & Contracts Draft v1)  
**Target Repository:** `F:\Playgrounds\Alamia-Multiportal-Automation-Saas`

---

## 1. Architectural Boundary

Alamia Automation is a **domain-agnostic** browser workflow discovery and multi-portal automation platform. It is organized into four strictly decoupled planes plus pluggable Domain Packs:

```text
┌──────────────────────────────────────────────────────────────────────┐
│                      PACKAGES / CONTRACTS (Canonical)                │
│   JSON Schema Draft 2020-12: DiscoveryPackage, WorkflowSpec,         │
│   AutomationDomain, PortalContext, ExecutionTask, WorkerContract     │
└──────────────┬───────────────────────────┬───────────────────────────┘
               │                           │
               ▼                           ▼
┌──────────────────────────────┐  ┌────────────────────────────────────┐
│  1. DISCOVERY STUDIO (TS)    │  │  2. CONTROL PLANE (Laravel 13)     │
│  apps/discovery-studio       │  │  apps/control-plane  [DEFERRED P4] │
│  - Chrome Extension (MV3)    │  │  - Tenants, Projects, Accounts     │
│  - chrome.debugger (CDP)     │  │  - Schedules, Leases, Monitoring   │
│  - Semantic Action Capture   │  │  - PWA-ready UI (stack TBD at P4)  │
│  - Redaction & Export        │  │  - REST + HMAC Worker API          │
└──────────────┬───────────────┘  └────────────────┬───────────────────┘
               │ Sanitized DiscoveryPackage        │ Versioned Lease (v2)
               ▼                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                  3. EXECUTION ENGINE (Python) [DEFERRED P2]          │
│  apps/execution-engine/src/alamia_automation/                        │
│  - Generic Runtime, AdapterRegistry, PortalContext, Capabilities     │
│  - Browser / HTTP Transport, Telemetry, Security, Error Taxonomy     │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ Dynamic Adapter Discovery
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                       4. DOMAIN PACKS (Pluggable)                    │
│  domains/visa-appointments/  (Domain Pack #1 — Scaffolded)           │
│  - Provider/Route Configs: gvc-greece, vfs-japan, vfs-austria        │
│  - Domain Schemas, Adapters, Research, Domain Contract Tests         │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Plane Responsibilities & Non-Negotiable Rules

### 2.1 `packages/contracts/` (Implemented Draft v1)
- Canonical language-neutral **JSON Schema Draft 2020-12** definitions.
- Shared across TypeScript (`apps/discovery-studio`), Python (`apps/execution-engine`), and PHP (`apps/control-plane`).
- **Rule:** Zero domain-specific terms (`visa`, `gvc`, `vfs`, `passport`, `embassy`, `japan`) may appear in core contract schemas.

### 2.2 `apps/discovery-studio/` (Planned — Next Milestone `P0/P1`)
- **Extension (`extension/`):** Chrome Manifest V3 extension using `chrome.debugger` (CDP Network, Page, DOMSnapshot) for deep network instrumentation paired with content scripts for semantic user actions and operator annotations.
- **Analyzer (`analyzer/`):** Event correlation (user action → network request/response), sensitive-data redaction, and `WorkflowSpec` reconstruction.
- **Rule:** Outputs generic browser workflow primitives (`authentication`, `otp_verification`, `form_submission`, `navigation`, `data_extraction`, `file_upload`, `payment_checkpoint`, `confirmation`, `human_intervention`).

### 2.3 `apps/execution-engine/` (Deferred — `P2`)
- Generic Python runtime that loads registered adapters via `AdapterRegistry` using an abstract `AutomationAdapter` interface (`capabilities`, `initialize`, `authenticate`, `discover`, `execute`, `verify`).
- Consumes versioned `PortalContext` and `ExecutionTask` contracts — never relies on global portal env vars like `BOOKING_PORTAL_URL`.
- **Reuse Strategy:** Proven Python components from `F:\Playgrounds\bookingbot` (`curl_cffi` TLS transport, `BrowserPersonaManager`, `GVCAdapter`) will be reviewed, extracted, and adapted into `domains/visa-appointments/` during `P2` — never copied wholesale.

### 2.4 `apps/control-plane/` (Deferred — `P4`)
- Future Laravel 13 multi-tenant SaaS backed by PostgreSQL, preserving REST + HMAC worker communication and atomic `FOR UPDATE SKIP LOCKED` lease semantics.
- Frontend stack will be finalized at `P4` with **PWA readiness** (Service Worker, Web Push, offline shell, mobile UX) as a first-class requirement (Livewire + Blade suggested; Inertia + Vue/React also under consideration).
- **Hard Gate:** Do not begin `apps/control-plane` implementation until `DiscoveryPackage` → `WorkflowSpec` → Python multi-portal coexistence (GVC + VFS Japan) is proven.

### 2.5 `domains/<domain-id>/` (Domain Pack #1 Scaffolded)
- Each domain pack registers:
  1. Domain metadata (`domain.yaml`)
  2. Provider & route configurations (`routes/<route-code>/`)
  3. Domain-specific data schemas (`schemas/`)
  4. Execution adapters (`adapters/<provider>/`)
  5. Sanitized research artifacts & contract compliance tests (`research/`, `tests/`)
- **Domain vs. Route:** A *domain* (e.g., `visa-appointments`) contains *providers* (e.g., `gvc`, `vfs`), and a provider operates independent *routes* (e.g., `gvc-pk-gr`, `vfs-pk-jp`, `vfs-pk-at`) with distinct base URLs, categories, and workflows.

---

## 3. Implemented vs. Proposed Matrix

| Component | Status |
| :--- | :--- |
| Repository foundation, `.gitignore`, `README.md`, `CONTRIBUTING.md` | **Implemented** |
| Architecture overview, roadmap, security/redaction policy, 5 ADRs | **Implemented** |
| `DiscoveryPackage` & `WorkflowSpec` JSON Schemas + sanitized fixtures | **Implemented (Draft v1.0.0)** |
| Automated contract & domain-neutrality validation suite (`tools/validation/`) | **Implemented** |
| `domains/visa-appointments/domain.yaml` manifest | **Scaffolded** |
| Remaining 4 contracts (`AutomationDomain`, `PortalContext`, `ExecutionTask`, `WorkerContract`) | **Proposed (`feat/contracts-v1`)** |
| Discovery Studio Chrome Extension MVP | **Proposed (`feat/discovery-extension-mvp`)** |
| Python Execution Engine & GVC/Japan adapters | **Proposed (`P2–P3`)** |
| Laravel 13 Control Plane | **Deferred (`P4`)** |

---

## 4. Cross-Cutting Platform Governance

See [Platform Governance, Commercial Controls & Pilot Priorities](./platform-governance-and-pilot-priorities.md) for the staged product priorities, minimum pilot invariants, Alamia-managed resources, tenant configuration boundaries, commercial entitlements, controlled confirmation delivery and future Control Plane integration points.

This is an evolving architecture direction. It does not supersede the current milestone roadmap or imply that all governance capabilities are implemented.
