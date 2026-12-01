<?php

namespace App\PortalControl\Console\Commands;

use App\PortalControl\Services\PlaybookSyncService;
use Illuminate\Console\Command;

class SyncPlaybooksCommand extends Command
{
    protected $signature = 'alamia:sync-playbooks {--domains-path= : Optional override path to domains/ directory}';

    protected $description = 'Sync structured country playbooks and route catalogs from domains/visa-appointments into the Control Plane DB.';

    public function handle(PlaybookSyncService $service): int
    {
        $path = $this->option('domains-path') ?: null;
        $synced = $service->syncFromDomains($path);

        if (empty($synced)) {
            $this->warn('No route.json files found to sync. Check ALAMIA_DOMAINS_PATH.');

            return self::FAILURE;
        }

        $this->info('Synced '.count($synced).' country playbooks: '.implode(', ', $synced));

        return self::SUCCESS;
    }
}
