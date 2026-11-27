# ADR-0004: Domain-Pack Isolation (Core vs. Vertical Domains)

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
Alamia Automation is positioned to automate multiple portal verticals, not exclusively visa/travel appointment portals. Hardcoding visa concepts (`visa_center`, `passportnumber`, `GVC`, `VFS`, `Japan`) into core contracts, discovery tools, or the execution runtime would force rewrites for every new business vertical.

## Decision
Enforce strict **Domain-Pack Isolation**:
- Core packages (`packages/contracts`, `apps/discovery-studio`, `apps/execution-engine`) must remain 100% domain-neutral.
- All vertical-specific entities, provider definitions, country/route configurations, applicant/domain schemas, and portal adapters reside under `domains/<domain-id>/` (starting with `domains/visa-appointments/`).
- Separate **Domain** (`visa-appointments`) from **Provider** (`gvc`, `vfs`) from **Route** (`gvc-pk-gr`, `vfs-pk-jp`, `vfs-pk-at`), storing operational context in versioned route configs rather than global environment variables.

## Consequences
- **Positive:** Adding a new portal (e.g., VFS Japan) or an entirely new industry vertical requires adding a domain pack / adapter + route config without modifying core runtime or discovery code.
- **Negative:** Requires upfront discipline and automated domain-neutrality checks in CI (`tools/validation/`).
