<?php

namespace Database\Seeders;

use Alamia\Core\Authorization\Models\SuperAdmin;
use App\Models\User;
use Illuminate\Database\Console\Seeds\WithoutModelEvents;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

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
    }
}
