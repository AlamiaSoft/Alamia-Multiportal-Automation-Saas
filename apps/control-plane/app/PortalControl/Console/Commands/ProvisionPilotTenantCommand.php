<?php

namespace App\PortalControl\Console\Commands;

use Alamia\Core\Tenant\Models\Tenant;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use App\PortalControl\Services\PlaybookSyncService;
use Illuminate\Console\Command;

class ProvisionPilotTenantCommand extends Command
{
    protected $signature = 'alamia:provision-pilot
        {--tenant=kamal-express : Tenant slug}
        {--name=KamalExpress : Agency display name}
        {--operator=Zeeshan Console : Worker client label}
        {--route=vfs-pk-jp : Initial route code to enable}
        {--quota=10 : Initial booking quota for the route}';

    protected $description = 'Provision a pilot agency tenant, initial country quota, synced playbooks, and print a one-time worker bearer token.';

    public function handle(PlaybookSyncService $playbooks): int
    {
        $tenantId = (string) $this->option('tenant');
        $name = (string) $this->option('name');
        $operator = (string) $this->option('operator');
        $routeCode = (string) $this->option('route');
        $quotaTotal = max(0, (int) $this->option('quota'));

        $tenant = Tenant::withoutEvents(function () use ($tenantId, $name) {
            return Tenant::updateOrCreate(
                ['id' => $tenantId],
                [
                    'name' => $name,
                    'email' => "ops@{$tenantId}.local",
                    'status' => 'active',
                    'plan' => 'pilot',
                ]
            );
        });

        $quota = RouteQuota::updateOrCreate(
            ['tenant_id' => $tenant->id, 'route_code' => $routeCode],
            [
                'enabled' => true,
                'quota_total' => $quotaTotal,
            ]
        );

        [$worker, $plaintextToken] = WorkerClient::issue(
            tenantId: $tenant->id,
            name: $operator,
            deviceLabel: 'local-workstation',
        );

        $synced = $playbooks->syncFromDomains();

        $this->info("Tenant provisioned: {$tenant->name} ({$tenant->id})");
        $this->info("Quota active: {$quota->route_code} => {$quota->quota_total} total ({$quota->remaining()} remaining)");
        $this->info('Synced playbooks: '.implode(', ', $synced));
        $this->newLine();
        $this->warn('SAVE THIS WORKER TOKEN ONCE (will not be shown again):');
        $this->line("ALAMIA_WORKER_API_TOKEN={$plaintextToken}");
        $this->line("Worker ID: {$worker->id} ({$worker->token_prefix}...)");

        return self::SUCCESS;
    }
}
