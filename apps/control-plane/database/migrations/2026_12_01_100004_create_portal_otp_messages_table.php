<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_otp_messages', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->string('channel', 16)->default('email')->index();
            $table->string('recipient', 180)->index();
            $table->string('sender', 180)->default('');
            $table->string('subject', 255)->default('');
            $table->string('detected_route_code', 64)->nullable()->index();
            $table->string('detected_portal_url', 255)->nullable();
            $table->text('otp_code_encrypted');
            $table->timestamp('received_at')->index();
            $table->timestamp('expires_at')->index();
            $table->timestamp('consumed_at')->nullable()->index();
            $table->uuid('consumed_by_lease_id')->nullable();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_otp_messages');
    }
};
