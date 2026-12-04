<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_payment_cards', function (Blueprint $table): void {
            $table->id();
            $table->string('tenant_id', 64)->index();
            $table->string('label', 80);
            $table->string('card_last4', 4);
            $table->string('registered_phone', 64);
            $table->string('bank_name', 80)->nullable();
            $table->boolean('is_active')->default(true);
            $table->string('notes', 255)->nullable();
            $table->timestamps();

            $table->unique(['tenant_id', 'card_last4', 'registered_phone'], 'portal_payment_cards_unique');
            $table->index(['tenant_id', 'is_active']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_payment_cards');
    }
};
