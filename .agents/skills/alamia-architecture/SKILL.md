---
name: alamia-architecture
description: Architectural rules, multi-tenancy boundaries, workspace membership, Spatie team-scoped RBAC, and layer isolation standards for the Alamia SaaS Platform Starter.
---

# Alamia Architecture Skill

This skill defines the foundational architecture rules, multi-tenant boundaries, workspace membership lifecycles, and layer isolation standards across the **Alamia SaaS Platform Starter**.

---

## 1. Core Architectural Topology

The system is structured as a modular monolith adhering to strict Domain-Driven Design (DDD):

```
Starter Kit Repository (The Product)
│
├── apps/                         <-- Runtime Application Entrypoints (admin, tenant, api)
├── modules/                      <-- Isolated Business Modules (TravelOS, CRM, Booking, etc.)
│     └── Alamia Module SDK      <-- nWidart orchestration + SaaS metadata (module.json)
├── packages/
│     └── alamia-core/            <-- Platform Kernel
│           ├── Platform API      <-- Contracts, Facades, DTOs, Events (Public SDK Boundary)
│           └── Platform Domains  <-- Tenant, Identity, Authorization, Billing, Audit, Settings
├── examples/                     <-- Reference Apps (Integration tests & DX validation only)
└── docker / docs / .ai/          <-- DevOps, AI Knowledgebase, and Specs
```

---

## 2. Multi-Tenancy & Workspace Membership Model (Slack / Asana Model)

The platform implements a multi-tenant workspace membership architecture:

1. **Stancl Tenant (`tenants` table)**:
   - Primary data isolation and workspace boundary.
   - String IDs (e.g. `'acme'`, `'globex'`).
   - Tracks subscription seat capacity via `max_seats` (default: 10).

2. **Workspace Membership (`tenant_user` pivot / `TenantMembership` model)**:
   - Tracks a user's membership in a tenant workspace.
   - Properties: `is_owner` (boolean), `status` (`'active'`, `'suspended'`), `joined_at`, `invited_by`.
   - Single source of truth for membership status; do **not** add raw role columns here.

3. **Spatie Team-Scoped Permissions (`tenant_id`)**:
   - Spatie Laravel Permission operates with `'teams' => true` and `'team_foreign_key' => 'tenant_id'`.
   - Roles and permissions are strictly isolated per tenant workspace.
   - A user can be `Admin` in Workspace A and `Agent` in Workspace B.

4. **Dynamic Context Initialization**:
   - `EnsureUserBelongsToTenant` and `SetPermissionsTeamContext` middlewares automatically invoke:
     ```php
     setPermissionsTeamId(tenant('id'));
     ```
   - When switching teams on a cached `User` model, relationships must be reset:
     ```php
     $user->unsetRelation('roles')->unsetRelation('permissions');
     ```

5. **Workspace Invitations (`tenant_invitations` table / `TenantInvitation` model)**:
   - Token-based invite lifecycle with 7-day expiration.
   - Validates available seats before issuance: `$tenant->hasAvailableSeats()`.

---

## 3. Strict Layer & Boundary Invariants

1. **The Public API Boundary**:
   - Business Modules (`modules/*`) and Application layers (`apps/*`) must depend **exclusively** on the **Platform API** (`Alamia\Core\Kernel\*`, `Alamia\Core\Platform\*`, Contracts, DTOs, and Facades).
   - Never import internal or concrete classes from another domain.

2. **Zero Cross-Module Coupling**:
   - Modules are completely isolated from each other.
   - `ModuleTravelOS` $\not\leftrightarrow$ `ModuleCRM`.
   - Cross-module communication must happen via domain events (`Event::dispatch`) or platform services.

3. **Code Navigation & CodeGraph**:
   - Use the `codegraph` MCP tool (`codegraph_explore`) for codebase questions, symbol definitions, and call paths.
   - Avoid manual full-text grep or glob scans when exploring the architecture.

4. **PHPStan Zero-Ignore Policy**:
   - Level 5 clean at all times (`phpstan.neon`).
   - Never add `@phpstan-ignore-*` without an associated GitHub issue or justified TODO.

---

## 4. Verification Checklist

- [ ] All database queries in tenant context filter by `tenant_id` or use `BelongsToTenant` trait.
- [ ] Role checks use Spatie's team-aware methods (`$user->hasRole('admin')` after `setPermissionsTeamId()`).
- [ ] Deptrac architecture rules pass with 0 violations (`vendor/bin/deptrac`).
- [ ] All platform commands pass `php artisan alamia:doctor`.
