---
name: automation-domain-authoring
description: >-
  Define independently versioned domain packs with metadata, routes, capabilities, configuration, adapters, fixtures and validation.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Automation Domain Authoring

## Purpose
Create domain packs that add business-specific automation behavior without contaminating the shared platform core.

## Activation
Use when introducing a new automation category, provider family, route, workflow catalogue or domain-specific configuration.

## Inputs
Domain goals; user journeys; provider/route inventory; workflow evidence; legal and operational constraints; core extension contracts.

## Procedure
1. Define the domain's purpose, terminology, scope and explicit exclusions.
2. Distinguish domain, provider, service, route, region/country and account concepts.
3. Declare capabilities and unsupported operations explicitly.
4. Define versioned configuration schemas with safe defaults and environment-specific secrets kept outside source control.
5. Place domain-specific workflows, adapters, fixtures, research and tests inside the domain pack.
6. Register the pack through stable core extension points rather than provider-specific conditionals in the core.
7. Provide representative fixtures and contract/conformance tests.
8. Document route differences instead of assuming all countries or provider deployments behave identically.
9. Validate that another unrelated domain can coexist without inheriting this pack's assumptions.

## Outputs
Domain manifest; route/configuration schemas; capability declarations; adapter registration; workflow definitions; fixtures; conformance tests; operating notes.

## Quality checks
- [ ] No domain-specific assumptions leak into shared core.
- [ ] Routes are explicit and uniquely identifiable.
- [ ] Unsupported capabilities fail clearly rather than silently falling back.
- [ ] Secrets and live customer data are excluded from committed configuration.

## Boundaries
Do not assume a provider's behavior is uniform across countries or routes. Do not encode undocumented workflows as facts. Respect service terms, user authorization and applicable law.
