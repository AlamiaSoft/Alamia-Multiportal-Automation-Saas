<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('portal_worker_clients', function (Blueprint $table) {
            $table->string('revoked_reason', 64)->nullable()->after('status');
            $table->timestamp('revoked_at')->nullable()->after('revoked_reason');
        });
    }

    public function down(): void
    {
        Schema::table('portal_worker_clients', function (Blueprint $table) {
            $table->dropColumn(['revoked_reason', 'revoked_at']);
        });
    }
};
