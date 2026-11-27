# ADR-0001: Monorepo Structure & Separation from Legacy `bookingbot`

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
The existing `bookingbot` repository evolved around a single visa appointment portal (GVC Greece) with tightly coupled FastAPI routes, Jinja2 templates, and GVC-specific worker assumptions. Expanding Alamia Automation into a broader, multi-domain browser automation platform inside `bookingbot` risks leaking visa-specific assumptions into core abstractions and destabilizing live production operations.

## Decision
Establish a fresh, dedicated Git monorepo at `F:\Playgrounds\Alamia-Multiportal-Automation-Saas` organized into:
- `packages/contracts` (canonical JSON Schemas) and language SDKs (`sdk-python`, `sdk-typescript`)
- `apps/discovery-studio` (Chrome Extension + workflow analyzer)
- `apps/execution-engine` (Python runtime)
- `apps/control-plane` (future Laravel 13 SaaS, deferred)
- `domains/` (isolated domain packs, starting with `domains/visa-appointments/`)
- `docs/`, `tools/`, `infrastructure/`

Preserve `bookingbot` untouched as the live GVC production/staging system and reference codebase. Reusable Python modules will be selectively reviewed and adapted, never copied wholesale.

## Consequences
- **Positive:** Clean domain-agnostic architecture; zero risk to live GVC operations; atomic cross-language contract updates inside one repository.
- **Negative:** Requires disciplined selective extraction of proven GVC execution modules during P2 rather than direct code reuse.
