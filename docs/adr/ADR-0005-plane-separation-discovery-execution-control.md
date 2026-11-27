# ADR-0005: Separation of Discovery, Execution, and Control Planes

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
Mixing browser discovery, unattended portal execution, and multi-tenant SaaS management into one monolith creates WAF/IP-ban blast radius, language-ecosystem friction, and premature SaaS overbuilding before discovery and execution contracts are proven.

## Decision
Separate the platform into three independent planes communicating exclusively via canonical contracts:
1. **Discovery Plane (`apps/discovery-studio`, TypeScript / Chrome MV3):** Human-operated browser recording, correlation, redaction, and `WorkflowSpec` reconstruction.
2. **Execution Plane (`apps/execution-engine`, Python):** Headless/browser automation runtime, pluggable `AdapterRegistry`, session/proxy isolation, and structured telemetry.
3. **Control Plane (`apps/control-plane`, Laravel 13 + PostgreSQL — Deferred to P4):** Multi-tenant SaaS, scheduling, atomic `SKIP LOCKED` leasing, REST + HMAC worker API, and notifications.
   - *Frontend Note:* The Control Plane UI must remain **PWA-ready** (Service Worker, Web Push, mobile responsiveness). Livewire + Blade is the current suggestion, while Inertia (Vue/React) remains an open option to be finalized at P4 (`PA-017`).

**Execution Gate:** Control-plane implementation (`P4`) must not begin until Discovery Studio (`P0–P1`) and multi-portal Python execution (`P2–P3`: GVC + VFS Japan) pass their acceptance criteria.

## Consequences
- **Positive:** Keeps SaaS IP space isolated from target portals; lets each plane use its strongest runtime (Chrome/TS for discovery, Python for execution, Laravel for SaaS); prevents porting unvalidated assumptions into Laravel.
- **Negative:** Introduces explicit cross-plane contract boundaries that must be versioned and tested.
