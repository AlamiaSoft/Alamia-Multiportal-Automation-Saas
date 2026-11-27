---
name: automation-adapter-engineering
description: >-
  Implement provider- or system-specific adapters behind stable automation interfaces with explicit capabilities, context, errors and conformance tests.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Automation Adapter Engineering

## Purpose
Implement replaceable adapters that connect a generic automation runtime to a specific portal, provider or external system.

## Activation
Use when designing adapter interfaces, registries, provider integrations, execution contexts or migrating provider-specific code into reusable components.

## Inputs
Core adapter contract; domain pack; workflow specification; execution context; capability requirements; existing implementation and test evidence.

## Procedure
1. Read the canonical contracts and inspect existing adapter implementations before changing interfaces.
2. Keep provider-specific selectors, endpoints, authentication details and quirks inside the adapter or its configuration.
3. Define initialization, capability discovery, health/readiness, operation results and structured error semantics.
4. Pass an explicit execution context; avoid global route URLs, site keys, account IDs or mutable process-wide state.
5. Make retries, idempotency, timeouts, cancellation and partial completion explicit per operation.
6. Register adapters through a registry/factory with deterministic selection and clear unsupported-provider errors.
7. Add conformance tests against the shared interface and provider-specific tests against sanitized fixtures or authorized test environments.
8. Preserve observability through correlation IDs and structured events without logging secrets or personal data.
9. Migrate legacy behavior incrementally and retain regression coverage for existing production routes.

## Outputs
Adapter interface implementation; registry entry; capability map; configuration schema; conformance tests; migration and operational notes.

## Quality checks
- [ ] Core runtime does not import provider-specific implementation details.
- [ ] Adapter selection is deterministic and route-aware.
- [ ] Errors and unsupported capabilities are explicit.
- [ ] Existing baseline behavior is covered by regression tests.

## Boundaries
Do not bypass access controls, CAPTCHA, rate limits or provider safeguards. Do not change live workflows or perform irreversible operations without authorization.
