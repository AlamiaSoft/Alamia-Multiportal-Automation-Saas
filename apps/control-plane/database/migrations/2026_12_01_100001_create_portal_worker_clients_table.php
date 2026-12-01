<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_worker_clients', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->string('name');
            $table->string('device_label')->default('');
            $table->string('token_hash', 64)->unique();
            $table->string('token_prefix', 16)->default('');
            $table->string('status', 20)->default('active')->index();
            $table->json('allowed_routes')->nullable();
            $table->timestamp('last_seen_at')->nullable();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_worker_clients');
    }
};
