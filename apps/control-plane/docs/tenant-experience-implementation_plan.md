# Phase 5 Implementation Plan — Tenant Experience Framework

This plan outlines the architecture and execution strategy for **Phase 5: Tenant Experience Framework**, as specified in [`docs/feature-tenant-experience.md`](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/docs/feature-tenant-experience.md).

The goal is to build a production-ready **Tenant Panel** (`/app` or tenant domain) that serves as the customer-facing administration portal for every SaaS built on Alamia. Business modules (CRM, Booking, AgencyOS, etc.) will inject functionality via platform registries rather than building standalone layouts, navigation, or settings screens.

---

## User Review Required

> [!IMPORTANT]
> **Panel Routing & Multi-Tenancy Resolution**:
> The Tenant Panel will be registered as a distinct Filament panel (`TenantPanelProvider`) at path `/app` (on central domains) and `/` (on tenant subdomains). It will enforce Stancl Tenancy middleware (`InitializeTenancyByDomainOrSubdomain` / `InitializeTenancyByPath`).

> [!NOTE]
> **Architecture & Extension Registries**:
> All extension registries (`NavigationRegistry`, `SettingsRegistry`, `WidgetRegistry`, `PermissionRegistry`) will be implemented as thread-safe singletons within `packages/alamia-core/src/Tenant/Experience/Registries`. Modules can register items during their boot lifecycle.

---

## Proposed Changes

### Core Platform Extension Engine (`packages/alamia-core`)

#### [NEW] [NavigationRegistry.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/packages/alamia-core/src/Tenant/Experience/Registries/NavigationRegistry.php)
- Stores menu items, navigation groups, icons, badges, and permissions injected by core domains and business modules.

#### [NEW] [SettingsRegistry.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/packages/alamia-core/src/Tenant/Experience/Registries/SettingsRegistry.php)
- Stores settings sections (General, Branding, Security, CRM, Agency, etc.) and schema fields contributed by core and modules.

#### [NEW] [WidgetRegistry.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/packages/alamia-core/src/Tenant/Experience/Registries/WidgetRegistry.php)
- Stores dashboard widgets contributed by platform domains and business modules based on active tenant licenses.

#### [NEW] [TenantExperienceServiceProvider.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/packages/alamia-core/src/Tenant/Providers/TenantExperienceServiceProvider.php)
- Binds registries in the container and registers initial core platform navigation, settings, and widgets.

---

### App Layer & Filament Panel (`app/`)

#### [NEW] [TenantPanelProvider.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Providers/Filament/TenantPanelProvider.php)
- Configures the customer-facing Filament Panel.
- Applies tenant tenancy middleware stack (`InitializeTenancyByDomainOrSubdomain`, `PreventAccessFromCentralDomains`).
- Integrates `NavigationRegistry` to dynamically register navigation items.

#### [NEW] [TenantDashboard.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/TenantDashboard.php)
- Custom tenant home page rendering stats, welcome banner, plan usage, recent activity, and dynamic `WidgetRegistry` widgets.

#### [NEW] [WorkspaceSettings.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/WorkspaceSettings.php)
- Workspace administration page: Company details, branding (logo/primary color), timezone, locale, currency, business hours, custom domain status.

#### [NEW] [UserManagement.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/UserManagement.php) & Team/Role pages
- Customer team member management, email invitations, role/permission assignment, and active session revoking.

#### [NEW] [BillingPortal.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/BillingPortal.php)
- Customer subscription plan view, invoice history, payment method management, quota & usage indicators (storage, API calls, seats).

#### [NEW] [TenantSettings.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/TenantSettings.php)
- Dynamic settings page rendering tabs and forms registered in `SettingsRegistry`.

#### [NEW] [NotificationInbox.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/NotificationInbox.php)
- Customer notification inbox, channel preferences, and security announcement feed.

#### [NEW] [TenantAuditLogs.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/TenantAuditLogs.php)
- Customer security audit trail, activity logs, login history, and API activity.

#### [NEW] [TenantDeveloperPortal.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/TenantDeveloperPortal.php)
- Customer-facing developer tools: API Keys management, Webhooks configuration, OAuth application clients, and rate limit meters.

#### [NEW] [InstalledModules.php](file:///f:/Playgrounds/Alamia-SaaS-Platform-Starter/app/Filament/Tenant/Pages/InstalledModules.php)
- Tenant-level module manager for enabling/disabling subscribed business modules within their workspace.

---

## Verification Plan

### Automated Tests
- `php artisan test --filter=TenantPanelTest`: Verify panel boots and responds under tenant domain context.
- `php artisan test --filter=TenantExperienceRegistriesTest`: Test registration and retrieval from `NavigationRegistry`, `SettingsRegistry`, and `WidgetRegistry`.
- `php artisan test --filter=TenantIsolationTest`: Assert strict tenant isolation across all tenant panel pages.

### Manual Verification
- Access tenant panel via tenant subdomain/path (e.g. `http://foo.localhost:8000/app` or `http://tenant1.localhost:8000/`).
- Verify workspace settings updates reflect in tenant context.
- Verify user invitations, roles, billing invoices, API key generation, and audit log generation.
- Verify module navigation items appear dynamically when module is enabled for tenant.
