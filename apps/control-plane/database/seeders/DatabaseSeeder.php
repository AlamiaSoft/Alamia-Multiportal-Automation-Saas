<?php

namespace Database\Seeders;

use Alamia\Core\Authorization\Models\SuperAdmin;
use Alamia\Core\Tenant\Models\Tenant;
use App\Models\User;
use App\PortalControl\Models\RouteQuota;
use Illuminate\Database\Console\Seeds\WithoutModelEvents;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;
use Modules\PortalControl\Database\Seeders\KamalExpressStaffSeeder;

class DatabaseSeeder extends Seeder
{
    use WithoutModelEvents;

    /**
     * Seed the application's database.
     */
    public function run(): void
    {
        $this->call([
            MarketingSeeder::class,
        ]);

        User::firstOrCreate(
            ['email' => 'admin@alamia.io'],
            [
                'name' => 'Super Admin',
                'external_id' => 'USR_ADMIN001',
                'password' => Hash::make('password'),
                'email_verified_at' => now(),
            ]
        );

        SuperAdmin::firstOrCreate(
            ['email' => 'admin@alamia.io'],
            [
                'external_id' => 'SAD_'.strtoupper(Str::random(8)),
                'name' => 'Platform Super Admin',
                'password' => Hash::make('password'),
                'status' => 'active',
                'email_verified_at' => now(),
            ]
        );

        // Seed default KamalExpress agency tenant, initial Japan quota, and staff accounts
        $tenant = Tenant::withoutEvents(fn () => Tenant::firstOrCreate(
            ['id' => 'kamal-express'],
            [
                'name' => 'KamalExpress',
                'email' => 'ops@kamalexpress.local',
                'status' => 'active',
                'plan' => 'pilot',
                'max_seats' => 10,
            ]
        ));

        RouteQuota::firstOrCreate(
            ['tenant_id' => $tenant->id, 'route_code' => 'vfs-pk-jp'],
            [
                'enabled' => true,
                'quota_total' => 10,
            ]
        );

        $this->call([
            KamalExpressStaffSeeder::class,
        ]);
    }
}
