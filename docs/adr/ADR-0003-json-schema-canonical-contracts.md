# ADR-0003: JSON Schema (Draft 2020-12) as Canonical Cross-Language Contract

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
Alamia Automation spans three runtimes: TypeScript (`apps/discovery-studio`), Python (`apps/execution-engine`), and PHP/Laravel (`apps/control-plane`). Independently defining data models in each language causes schema drift, silent serialization bugs, and fragile integrations.

## Decision
Adopt **JSON Schema Draft 2020-12** under `packages/contracts/schemas/` as the single canonical contract specification for:
- `DiscoveryPackage`
- `WorkflowSpec`
- `AutomationDomain`
- `PortalContext`
- `ExecutionTask`
- `WorkerContract`

All TypeScript interfaces/validators (`packages/sdk-typescript`), Python Pydantic models (`packages/sdk-python`), and future Laravel DTOs/FormRequests must validate against these schemas and their shared sanitized fixtures (`packages/contracts/fixtures/`).

## Consequences
- **Positive:** Language-neutral, versioned, machine-verifiable contracts with automated cross-language compatibility tests from day one.
- **Negative:** Contract changes require updating the JSON Schema and fixtures first before modifying consumer apps.
