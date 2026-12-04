<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('portal_otp_messages', function (Blueprint $table): void {
            $table->string('otp_purpose', 32)->default('portal_login')->after('detected_portal_url')->index();
            $table->string('card_last4', 4)->nullable()->after('otp_purpose')->index();
        });
    }

    public function down(): void
    {
        Schema::table('portal_otp_messages', function (Blueprint $table): void {
            $table->dropIndex(['otp_purpose']);
            $table->dropIndex(['card_last4']);
            $table->dropColumn(['otp_purpose', 'card_last4']);
        });
    }
};
