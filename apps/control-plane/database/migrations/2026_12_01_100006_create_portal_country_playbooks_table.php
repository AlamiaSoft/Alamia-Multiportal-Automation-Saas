<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('portal_country_playbooks', function (Blueprint $table) {
            $table->id();
            $table->string('route_code', 64)->unique();
            $table->string('domain_id', 64)->default('visa-appointments');
            $table->string('provider_code', 32)->default('vfs');
            $table->string('title', 160);
            $table->string('origin_region', 16)->default('');
            $table->string('destination_region', 16)->default('');
            $table->string('base_url', 255)->default('');
            $table->string('route_header', 64)->default('')->index();
            $table->string('rollout_status', 24)->default('PILOT')->index();
            $table->string('workflow_version', 32)->default('1.0.0');
            $table->json('catalog_json')->nullable();
            $table->json('appointment_paths_json')->nullable();
            $table->json('verification_policy_json')->nullable();
            $table->json('workflow_steps_json')->nullable();
            $table->longText('operator_guide_md')->nullable();
            $table->text('sample_csv')->nullable();
            $table->timestamp('synced_at')->nullable();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('portal_country_playbooks');
    }
};
