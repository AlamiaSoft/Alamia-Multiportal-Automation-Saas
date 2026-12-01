<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_booking_leases', function (Blueprint $table) {
            $table->uuid('id')->primary();
            $table->string('tenant_id')->index();
            $table->unsignedBigInteger('worker_client_id')->nullable()->index();
            $table->string('route_code', 64)->index();
            $table->string('center_code', 64)->default('');
            $table->string('category_code', 120)->default('');
            $table->string('sub_category_code', 180)->default('');
            $table->string('idempotency_key', 128)->nullable();
            $table->string('applicant_hash', 64)->default('');
            $table->string('status', 32)->default('RESERVED')->index();
            $table->string('portal_ref_no', 128)->nullable()->index();
            $table->timestamp('reserved_at')->nullable();
            $table->timestamp('expires_at')->nullable()->index();
            $table->timestamp('payment_stage_at')->nullable();
            $table->timestamp('completed_at')->nullable();
            $table->json('metadata')->nullable();
            $table->timestamps();

            $table->unique(['tenant_id', 'idempotency_key']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_booking_leases');
    }
};
