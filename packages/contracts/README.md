# Alamia Automation — Canonical Contracts (`packages/contracts`)

This package is the **single source of truth** for data structures shared across:
- **Discovery Studio** (`apps/discovery-studio`, TypeScript)
- **Execution Engine** (`apps/execution-engine`, Python via `packages/sdk-python`)
- **Control Plane** (`apps/control-plane`, Laravel 13 / PHP — deferred to P4)
- **Domain Packs** (`domains/*`)

All canonical schemas use **JSON Schema Draft 2020-12** (`https://json-schema.org/draft/2020-12/schema`).  
Do **not** independently invent incompatible models in TypeScript, Python, or PHP.

---

## Contract Inventory (All 6 Core Contracts Implemented — v1.0.0)

| Contract | Schema File | Status | Purpose |
| :--- | :--- | :--- | :--- |
| **`DiscoveryPackage`** | [`schemas/discovery-package.schema.json`](schemas/discovery-package.schema.json) | **Implemented (v1.0.0)** | Sanitized output exported by Discovery Studio (session metadata, semantic actions, CDP network inventory, correlated steps, evidence refs, redaction audit). |
| **`WorkflowSpec`** | [`schemas/workflow-spec.schema.json`](schemas/workflow-spec.schema.json) | **Implemented (v1.0.0)** | Domain-neutral reconstructed browser workflow specification (steps, transitions, auth/OTP/payment/HITL checkpoints, evidence confidence, capability declarations). |
| **`AutomationDomain`** | [`schemas/automation-domain.schema.json`](schemas/automation-domain.schema.json) | **Implemented (v1.0.0)** | Domain-pack registration manifest, provider definitions, routes, and capability declarations. |
| **`PortalContext`** | [`schemas/portal-context.schema.json`](schemas/portal-context.schema.json) | **Implemented (v1.0.0)** | Provider, route, region, versioned non-secret route configuration, consented OTP retrieval policy (`authorized_email` / `webhook` / `manual_hitl`), and pacing rules. |
| **`ExecutionTask`** | [`schemas/execution-task.schema.json`](schemas/execution-task.schema.json) | **Implemented (v1.0.0)** | Work unit dispatched to an execution adapter (`monitor`, `discover`, `execute`, `verify`) with opaque `account_ref` / `proxy_ref` / `otp_channel_ref`. |
| **`WorkerContract`** | [`schemas/worker-contract.schema.json`](schemas/worker-contract.schema.json) | **Implemented (v1.0.0)** | Versioned REST + HMAC worker registration, zero-secret lease grant envelope, and provider-aware error taxonomy. |
