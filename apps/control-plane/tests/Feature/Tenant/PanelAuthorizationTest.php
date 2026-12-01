<?php

namespace Tests\Feature\Tenant;

use Alamia\Core\Authorization\Models\SuperAdmin;
use Alamia\Core\Tenant\Models\Tenant;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;
use Tests\TestCase;

class PanelAuthorizationTest extends TestCase
{
    use RefreshDatabase;

    public function test_tenant_admin_cannot_access_platform_admin_panel(): void
    {
        $tenant = Tenant::create([
            'id' => 'acme-test',
            'name' => 'Acme Test Corp',
            'plan' => 'growth',
            'status' => 'active',
        ]);

        $tenantUser = User::create([
            'name' => 'Tenant Admin',
            'email' => 'admin@tenantcorp.com',
            'password' => Hash::make('password'),
            'external_id' => 'USR_'.strtoupper(Str::random(8)),
        ]);

        $tenantUser->tenants()->attach($tenant->id, ['role' => 'admin']);

        $response = $this->actingAs($tenantUser)->get('/admin');
        $response->assertNotFound();
    }

    public function test_super_admin_can_access_platform_admin_panel(): void
    {
        $superAdminUser = User::create([
            'name' => 'Platform Super Admin',
            'email' => 'super@alamia.io',
            'password' => Hash::make('password'),
            'external_id' => 'USR_'.strtoupper(Str::random(8)),
        ]);

        SuperAdmin::create([
            'name' => 'Platform Super Admin',
            'email' => 'super@alamia.io',
            'password' => Hash::make('password'),
            'status' => 'active',
        ]);

        $response = $this->actingAs($superAdminUser)->get('/admin');
        $response->assertSuccessful();
    }
}
