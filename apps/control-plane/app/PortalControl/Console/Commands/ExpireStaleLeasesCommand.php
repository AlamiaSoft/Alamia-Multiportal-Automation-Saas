<?php

namespace App\PortalControl\Console\Commands;

use App\PortalControl\Services\QuotaLeaseService;
use Illuminate\Console\Command;

class ExpireStaleLeasesCommand extends Command
{
    protected $signature = 'alamia:expire-stale-leases';

    protected $description = 'Expire timed-out RESERVED booking leases and release reserved quota safely.';

    public function handle(QuotaLeaseService $service): int
    {
        $count = $service->expireStaleReservedLeases();
        $this->info("Expired {$count} stale RESERVED booking lease(s).");

        return self::SUCCESS;
    }
}
