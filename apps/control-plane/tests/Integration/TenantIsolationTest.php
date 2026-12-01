<?php

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

test('tenants have isolated databases', function () {
    $tenant1 = Tenant::create(['id' => 'tenant1_'.uniqid()]);
    app(Alamia\Core\Tenant\Contracts\TenantDatabaseProvisioner::class)->provision($tenant1);

    $tenant2 = Tenant::create(['id' => 'tenant2_'.uniqid()]);
    app(Alamia\Core\Tenant\Contracts\TenantDatabaseProvisioner::class)->provision($tenant2);

    // Initialize Tenant 1 and create a test table
    tenancy()->initialize($tenant1);
    Schema::create('test_data', function (Blueprint $table) {
        $table->id();
        $table->string('name');
    });
    DB::table('test_data')->insert(['name' => 'Data One']);
    $count1 = DB::table('test_data')->count();

    // Switch to Tenant 2 and create a test table
    tenancy()->initialize($tenant2);
    Schema::create('test_data', function (Blueprint $table) {
        $table->id();
        $table->string('name');
    });
    DB::table('test_data')->insert(['name' => 'Data Two']);

    // Tenant 2 should only see its own data
    $count2 = DB::table('test_data')->count();
    $data2 = DB::table('test_data')->first();

    // Switch back to Tenant 1
    tenancy()->initialize($tenant1);
    $data1 = DB::table('test_data')->first();

    // Cleanup (End tenancy)
    tenancy()->end();

    expect($count1)->toBe(1)
        ->and($count2)->toBe(1)
        ->and($data1->name)->toBe('Data One')
        ->and($data2->name)->toBe('Data Two');
});
