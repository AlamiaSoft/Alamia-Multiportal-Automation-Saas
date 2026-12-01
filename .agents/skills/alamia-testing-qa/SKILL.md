---
name: alamia-testing-qa
description: Testing conventions, Pest/PHPUnit test suites, tenant context helpers, PHPStan zero-error policy, and Deptrac boundary verification in Alamia SaaS Platform Starter.
---

# Alamia Testing & QA Skill

This skill outlines the standard testing conventions, tenant isolation test helpers, static analysis rules, and QA workflows for the **Alamia SaaS Platform Starter**.

---

## 1. Test Suite Structure & Hierarchy

```
tests/
├── Feature/          <-- End-to-end HTTP, API, and workspace flow tests
├── Unit/             <-- Isolated unit tests for DTOs, value objects, and algorithms
├── Platform/         <-- Kernel smoke tests, module loading, and tenant lifecycle
└── Architecture/     <-- Deptrac layer and boundary enforcement
```

---

## 2. Tenant Context & Test Setup Standard

When testing tenant-scoped features (APIs, controllers, models, or MCP endpoints):

```php
use App\Models\User;
use Alamia\Core\Tenant\Models\Tenant;
use Spatie\Permission\Models\Role;

beforeEach(function () {
    // 1. Create tenant workspace
    $this->tenant = Tenant::create([
        'id' => 'acme',
        'name' => 'Acme Travel',
    ]);

    // 2. Initialize Stancl Tenancy
    tenancy()->initialize($this->tenant);
    setPermissionsTeamId($this->tenant->id);

    // 3. Create and assign user
    $this->user = User::factory()->create();
    $this->tenant->addMember($this->user);

    $role = Role::create(['name' => 'admin', 'tenant_id' => $this->tenant->id]);
    $this->user->assignRole($role);
});

afterEach(function () {
    tenancy()->end();
});
```

---

## 3. Testing Spatie Team-Scoped Permissions

When testing team-switching or membership isolation:
- Always call `setPermissionsTeamId($tenantId)` before checking `$user->hasRole()`.
- If the `$user` model was previously loaded, call `$user->unsetRelation('roles')->unsetRelation('permissions')` before asserting against a different tenant context.

---

## 4. MCP Copilot Endpoint Testing

Test JSON-RPC 2.0 requests via standard HTTP post:

```php
it('lists all registered copilot tools', function () {
    $response = $this->actingAs($this->user)
        ->postJson("/app/{$this->tenant->id}/travelos/copilot/mcp", [
            'jsonrpc' => '2.0',
            'id' => 1,
            'method' => 'tools/list',
        ]);

    $response->assertOk()
        ->assertJsonPath('result.tools.0.name', 'travelos_search_customer');
});
```

---

## 5. QA Gates & Commands

Run these four checks before submitting or committing code:

1. **PHPUnit / Pest Test Suite**:
   ```bash
   php artisan test
   ```
2. **PHPStan Static Analysis** (Level 5 Clean):
   ```bash
   vendor/bin/phpstan analyse --memory-limit=2G
   ```
3. **Deptrac Architecture Verification** (0 Violations):
   ```bash
   vendor/bin/deptrac
   ```
4. **Alamia Platform Doctor Diagnostic**:
   ```bash
   php artisan alamia:doctor
   ```
