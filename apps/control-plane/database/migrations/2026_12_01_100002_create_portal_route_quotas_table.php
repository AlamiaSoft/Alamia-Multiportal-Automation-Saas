<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_route_quotas', function (Blueprint $table) {
            $table->id();
            $table->string('tenant_id')->index();
            $table->string('route_code', 64)->index();
            $table->boolean('enabled')->default(true);
            $table->unsignedInteger('quota_total')->default(0);
            $table->unsignedInteger('quota_reserved')->default(0);
            $table->unsignedInteger('quota_used')->default(0);
            $table->timestamp('expires_at')->nullable();
            $table->text('notes')->nullable();
            $table->timestamps();

            $table->unique(['tenant_id', 'route_code']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_route_quotas');
    }
};
