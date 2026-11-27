---
name: automation-platform-architecture
description: >-
  Design and review domain-agnostic automation platforms, separating shared core, discovery, execution, control plane and domain packs.
license: MIT
metadata:
  type: specialist-capability
  category: engineering
  version: "1.0.0"
---

# Automation Platform Architecture

## Purpose
Design or review a reusable automation platform whose core remains independent of individual business domains and portal providers.

## Activation
Use when defining platform boundaries, adding an automation domain, reviewing cross-component responsibilities, or making architectural decisions affecting discovery, execution or orchestration.

## Inputs
Product goals; repository structure; existing systems and reusable code; domain requirements; runtime constraints; security and deployment requirements.

## Procedure
1. Inspect the repository, current architecture, conventions and existing implementation before proposing changes.
2. Define bounded responsibilities for shared core, discovery tooling, execution engines, control plane, SDKs and domain packs.
3. Keep domain concepts and provider-specific behavior out of generic contracts and runtime code.
4. Model domain, provider, route, workflow, capability and execution context as distinct concepts where their semantics differ.
5. Define ownership, dependency direction, extension points and versioned interfaces.
6. Evaluate build-versus-reuse options and identify migration boundaries for legacy systems.
7. Record material decisions as ADRs with context, options, consequences and status.
8. Validate the architecture against at least one existing domain and one plausible unrelated domain.

## Outputs
Architecture overview; component and dependency diagrams; domain boundaries; extension model; migration plan; ADRs; unresolved-decision register.

## Quality checks
- [ ] Shared core has no provider- or domain-specific assumptions.
- [ ] Domain packs can be added without modifying unrelated domain implementations.
- [ ] Dependencies point toward stable contracts rather than concrete providers.
- [ ] Decisions distinguish approved architecture from proposals.

## Boundaries
Do not create abstractions without a demonstrated extension need. Do not redesign unrelated systems or migrate production workloads without explicit approval.
