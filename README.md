# Alamia Automation — Multi-Portal Automation Platform

**Status:** Foundation Milestone (`feat/repository-foundation`)  
**Scope:** Domain-agnostic browser workflow discovery, specification, execution, and control-plane platform.

---

## Core Architectural Principle

> **Alamia Automation Core does not know what a visa appointment, GVC, VFS, or Japan is.**  
> Every vertical-specific portal, route, schema, and adapter lives inside an isolated **Domain Pack** (`domains/<domain-name>/`).

The platform follows a strict evidence-backed automation lifecycle:

```text
Discover → Analyze → Reconstruct → Validate → Implement → Execute → Monitor → Detect Changes
```

---

## Repository Layout

| Path | Role | Current Status |
| :--- | :--- | :--- |
| [`packages/contracts/`](packages/contracts/README.md) | Canonical language-neutral JSON Schemas (shared by TypeScript, Python, PHP) | **Implemented (Draft v1):** `DiscoveryPackage`, `WorkflowSpec` + sanitized fixtures + validator |
| [`docs/architecture/`](docs/architecture/overview.md) | System boundaries, security/redaction policy, and implementation roadmap | **Implemented** |
| [`docs/adr/`](docs/adr/) | Architecture Decision Records (`ADR-0001` – `ADR-0005`) | **Implemented** |
| [`tools/validation/`](tools/validation/) | Cross-language contract validation & hygiene test suite | **Implemented** |
| [`domains/visa-appointments/`](domains/visa-appointments/domain.yaml) | First domain pack (GVC Greece baseline, VFS Japan production target, VFS Austria pilot) | **Scaffolded** (metadata only; implementation deferred to P1–P3) |
| `apps/discovery-studio/` | Chrome Extension (Manifest V3, `chrome.debugger` CDP) + workflow analyzer | **Deferred** (Next milestone: `feat/discovery-extension-mvp`) |
| `apps/execution-engine/` | Generic Python automation runtime (`AdapterRegistry`, `PortalContext`, capabilities) | **Deferred** (P2: `feat/python-execution-engine`) |
| `apps/control-plane/` | Laravel 13 multi-tenant SaaS control plane (PWA-ready frontend TBD) | **Deferred** (P4: after Python execution & multi-portal coexistence pass) |
| `packages/sdk-python/`, `packages/sdk-typescript/` | Contract validators & typed wrappers generated/maintained against `packages/contracts` | **Deferred** (P0/P1 follow-up) |

---

## Security & Repository Rules

1. **Zero secrets or PII in Git:** Never commit real credentials, passwords, OTPs, cookies, session tokens, applicant PII, or payment details.
2. **No raw HAR or raw browser recordings in Git:** Only sanitized, redacted fixtures belong in `packages/contracts/fixtures/` or `tests/`.
3. **No production portal secrets/configs in public examples.**
4. **Domain-neutral core:** `packages/contracts`, `apps/discovery-studio`, and `apps/execution-engine` must never import or hardcode domain-specific concepts.
5. **Architecture changes require an ADR** in `docs/adr/`.

---

## Running Contract Validation

```powershell
# Python contract validation (uses jsonschema Draft 2020-12)
python tools/validation/validate_contracts.py
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for branching conventions and PR gates, and [`docs/architecture/roadmap.md`](docs/architecture/roadmap.md) for the milestone execution order.
