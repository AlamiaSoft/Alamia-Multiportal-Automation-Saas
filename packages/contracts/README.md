# Alamia Automation — Canonical Contracts (`packages/contracts`)

This package is the **single source of truth** for data structures shared across:
- **Discovery Studio** (`apps/discovery-studio`, TypeScript)
- **Execution Engine** (`apps/execution-engine`, Python)
- **Control Plane** (`apps/control-plane`, Laravel 13 / PHP — deferred to P4)
- **Domain Packs** (`domains/*`)

All canonical schemas use **JSON Schema Draft 2020-12** (`https://json-schema.org/draft/2020-12/schema`).  
Do **not** independently invent incompatible models in TypeScript, Python, or PHP.

---

## Contract Inventory

| Contract | Schema File | Status | Purpose |
| :--- | :--- | :--- | :--- |
| **`DiscoveryPackage`** | [`schemas/discovery-package.schema.json`](schemas/discovery-package.schema.json) | **Implemented (Draft v1.0.0)** | Sanitized output exported by Discovery Studio (session metadata, semantic actions, CDP network inventory, correlated steps, evidence refs, redaction audit). |
| **`WorkflowSpec`** | [`schemas/workflow-spec.schema.json`](schemas/workflow-spec.schema.json) | **Implemented (Draft v1.0.0)** | Domain-neutral reconstructed browser workflow specification (steps, transitions, auth/OTP/payment/HITL checkpoints, evidence confidence, capability declarations). |
| **`AutomationDomain`** | `schemas/automation-domain.schema.json` | *Planned (`feat/contracts-v1`)* | Domain-pack registration manifest, provider definitions, and capability declarations. |
| **`PortalContext`** | `schemas/portal-context.schema.json` | *Planned (`feat/contracts-v1`)* | Provider, route, country/region, versioned non-secret route configuration, and runtime context. |
| **`ExecutionTask`** | `schemas/execution-task.schema.json` | *Planned (`feat/contracts-v1`)* | Work unit dispatched to an execution adapter (`monitor`, `discover`, `execute`, `verify`). |
| **`WorkerContract`** | `schemas/worker-contract.schema.json` | *Planned (`feat/contracts-v1`)* | Versioned REST + HMAC worker registration, lease acquisition, lease-scoped credential resolution, and provider-aware error taxonomy. |

---

## Fixtures

Sanitized test fixtures live in [`fixtures/`](fixtures/):
- `discovery-package.valid.sample.json` — Valid, redacted generic portal discovery package.
- `discovery-package.invalid.unredacted.json` — Negative fixture proving the schema rejects unredacted/missing redaction metadata.
- `workflow-spec.valid.sample.json` — Valid generic reconstructed workflow specification with HITL checkpoint.
