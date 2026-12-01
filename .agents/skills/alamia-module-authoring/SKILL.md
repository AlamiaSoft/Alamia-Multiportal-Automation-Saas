---
name: alamia-module-authoring
description: Step-by-step guide and DDD conventions for scaffolding, developing, and registering business modules in the Alamia SaaS Platform Starter.
---

# Alamia Module Authoring Skill

This skill provides the standard recipe for creating, structuring, and registering business modules in the **Alamia SaaS Platform Starter** (`modules/<ModuleName>/`).

---

## 1. Scaffolding a Business Module

Always use the built-in generator CLI to create new modules with the standard 24-folder Domain-Driven Design (DDD) layout:

```bash
php artisan alamia:make-module <ModuleName>
```

This creates `modules/<ModuleName>/` with:
- `module.json` (Alamia SaaS Manifest)
- `app/Providers/<ModuleName>ServiceProvider.php`
- `app/Providers/<ModuleName>PlatformContribution.php`
- `src/` (Actions, Contracts, DTOs, Events, Http, Models, Queries, Services, etc.)
- `database/migrations/`
- `routes/api.php` and `routes/web.php`
- `tests/` (Pest / PHPUnit feature & unit tests)

---

## 2. The 24-Folder DDD Internal Layout

Inside `modules/<ModuleName>/src/`:

```
src/
├── Actions/        <-- Single-purpose transactional write actions (e.g. ConvertLeadAction)
├── Contracts/      <-- Domain contracts and interfaces
├── DTOs/           <-- Immutable typed data transfer objects
├── Enums/          <-- PHP 8.1+ backed enums (e.g. BookingStatus, LeadSource)
├── Events/         <-- Domain lifecycle events (e.g. BookingConfirmed)
├── Exceptions/     <-- Domain-specific runtime exceptions
├── Http/
│   ├── Controllers/ <-- Slim REST API / Inertia controllers
│   ├── Requests/    <-- Form request validation classes
│   └── Resources/   <-- JSON:API resource transformers
├── Listeners/      <-- Event listeners responding to domain or platform events
├── Models/         <-- Eloquent models with BelongsToTenant and HasExternalId
│   └── Traits/     <-- Shared domain traits (e.g. BelongsToBranch)
├── Notifications/  <-- Channel-aware tenant notifications
├── Policies/       <-- Authorization policies
├── Queries/        <-- Read-optimized query objects (e.g. SalesReportQuery)
├── Services/       <-- Multi-step business orchestration services
└── ValueObjects/   <-- Domain value objects
```

---

## 3. Platform Integration & Contributions

### A. Experience Engine Contribution (`PlatformContribution`)

Register module navigation and feature flags dynamically:

```php
<?php

declare(strict_types=1);

namespace Modules\TravelOS\Providers;

use Alamia\Core\Kernel\Experience\Contracts\PlatformContribution;
use Alamia\Core\Kernel\Experience\Facades\Experience;
use Alamia\Core\Kernel\Experience\DTOs\NavigationItem;

class TravelOSPlatformContribution extends PlatformContribution
{
    public function navigation(): void
    {
        Experience::navigation()->tenant()->add(
            NavigationItem::make('travelos')
                ->label('Travel Agency')
                ->icon('heroicon-o-globe-alt')
                ->group('TravelOS')
                ->feature('travelos')
        );
    }
}
```

### B. Module Service Provider Registration

Register the contribution in your module's `ServiceProvider`:

```php
public function register(): void
{
    parent::register();

    config(['experience.contributions' => array_merge(
        config('experience.contributions', []),
        [TravelOSPlatformContribution::class]
    )]);
}
```

---

## 4. Tenant Routing Standard

All API and web routes must be strictly tenant-scoped using path-based resolution:

```php
Route::prefix('{tenant}/api/v1/travelos')
    ->middleware([
        \Stancl\Tenancy\Middleware\InitializeTenancyByPath::class,
        'auth:sanctum',
        'check_tenant_status',
        'user_belongs_to_tenant',
    ])
    ->name('travelos.')
    ->group(function () {
        Route::apiResource('bookings', BookingController::class);
        Route::post('bookings/{booking}/confirm', [BookingController::class, 'confirm']);
    });
```

---

## 5. Model Standard Checklist

Every Eloquent model in a business module **must**:
1. Use `Alamia\Core\Tenant\Models\Traits\BelongsToTenant` for automatic tenant scoping.
2. Use `Alamia\Core\Shared\Traits\HasExternalId` with a 3-character prefix (e.g. `'BKG'`, `'CUS'`, `'TKT'`).
3. Use `SoftDeletes` for enterprise safety and auditability.
4. Cast decimal financial amounts with `'decimal:2'` and dates with `'datetime'` / `'date'`.
