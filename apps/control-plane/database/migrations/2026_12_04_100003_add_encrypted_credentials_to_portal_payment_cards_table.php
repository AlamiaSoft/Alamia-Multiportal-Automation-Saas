<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('portal_payment_cards', function (Blueprint $table): void {
            $table->string('cardholder_name', 120)->nullable()->after('bank_name');
            $table->text('card_number_encrypted')->nullable()->after('cardholder_name');
            $table->text('expiry_month_encrypted')->nullable()->after('card_number_encrypted');
            $table->text('expiry_year_encrypted')->nullable()->after('expiry_month_encrypted');
            $table->text('cvv_encrypted')->nullable()->after('expiry_year_encrypted');
            $table->boolean('auto_pay_enabled')->default(false)->after('is_active')->index();
            $table->json('authorized_routes')->nullable()->after('auto_pay_enabled');
        });
    }

    public function down(): void
    {
        Schema::table('portal_payment_cards', function (Blueprint $table): void {
            $table->dropIndex(['auto_pay_enabled']);
            $table->dropColumn([
                'cardholder_name',
                'card_number_encrypted',
                'expiry_month_encrypted',
                'expiry_year_encrypted',
                'cvv_encrypted',
                'auto_pay_enabled',
                'authorized_routes',
            ]);
        });
    }
};
