# Implementation Roadmap & Milestone Dependencies

**Core Lifecycle Proof Goal:**  
> *Can an operator record a real browser workflow, can Alamia reconstruct it accurately into a validated `WorkflowSpec`, and can a Python execution engine consume that specification across multiple portals?*

---

## Milestone Sequence

| Priority | Milestone | Branch | Scope & Key Deliverables | Dependency | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P0** | **Repository Foundation** | `feat/repository-foundation` | Monorepo layout, Git rules, architecture docs, 5 ADRs, `DiscoveryPackage` & `WorkflowSpec` JSON Schemas, sanitized fixtures, contract validator. | None | **Complete (Pending Review)** |
| **P0** | **Remaining Core Contracts** | `feat/contracts-v1` | Author `AutomationDomain`, `PortalContext`, `ExecutionTask`, `WorkerContract` JSON Schemas + TypeScript/Python SDK validators (`sdk-typescript`, `sdk-python`). | Repository Foundation | Planned |
| **P0** | **Discovery Studio Extension MVP** | `feat/discovery-extension-mvp` | Chrome MV3 shell (Start/Pause/Resume/Stop, active-tab badge), content-script semantic action capture, explicit recording consent UI. | `feat/contracts-v1` | Planned |
| **P0** | **Network Intelligence & Redaction** | `feat/network-intelligence` | `chrome.debugger` (CDP Network, Page, DOMSnapshot), automatic PII/secret/token redaction engine, sanitized `DiscoveryPackage` + redacted HAR export. | `feat/discovery-extension-mvp` | Planned |
| **P1** | **Workflow Reconstruction** | `feat/workflow-reconstruction` | `apps/discovery-studio/analyzer` — action-to-network correlation, confidence scoring, `DiscoveryPackage` → `WorkflowSpec` compiler. | `feat/network-intelligence` | Planned |
| **P1** | **VFS Austria Discovery Pilot** | `feat/visa-domain-pack` | Authorized human-operated recording of VFS Austria login/OTP/applicant/appointment progression (stopping before irreversible payment); reviewed `WorkflowSpec`. | `feat/workflow-reconstruction` | Planned |
| **P2** | **Python Execution Engine & GVC Baseline** | `feat/python-execution-engine` | `AdapterRegistry`, `PortalContext`, `AutomationAdapter` interface, selective extraction of GVC Greece adapter from `bookingbot` into `domains/visa-appointments/adapters/gvc/`. | `feat/contracts-v1`, `feat/visa-domain-pack` | Planned |
| **P3** | **VFS Japan Production Portal** | `feat/vfs-japan-adapter` | Discovery recording + route config + independent VFS Japan adapter + concurrent GVC + Japan coexistence tests. | `feat/python-execution-engine`, `feat/workflow-reconstruction` | Planned |
| **P4** | **Laravel 13 Control Plane** | `feat/control-plane-laravel` | Multi-tenant SaaS on PostgreSQL, REST + HMAC Worker API, atomic `SKIP LOCKED` leasing, PWA-ready frontend (Livewire/Blade vs. Inertia finalized here). | **Hard Gate:** P2 + P3 coexistence passing | Deferred |

---

## Explicitly Deferred Until Product Proof (P0–P3)
- Tenant billing & subscription management
- Full multi-user RBAC & admin dashboards
- Visual drag-and-drop workflow designer
- Public domain-pack marketplace
- Large-scale distributed worker orchestration
