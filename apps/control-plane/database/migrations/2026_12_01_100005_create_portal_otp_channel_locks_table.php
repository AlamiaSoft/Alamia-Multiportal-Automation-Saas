<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_otp_channel_locks', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->string('recipient', 180);
            $table->string('route_code', 64)->default('');
            $table->uuid('locked_by_lease_id')->nullable();
            $table->timestamp('requested_at')->nullable();
            $table->timestamp('locked_until')->nullable()->index();
            $table->timestamp('cooldown_until')->nullable()->index();
            $table->timestamps();

            $table->unique(['tenant_id', 'recipient']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_otp_channel_locks');
    }
};
