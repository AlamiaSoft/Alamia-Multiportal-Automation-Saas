<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Widgets;

use Alamia\Core\Tenant\Models\Tenant;
use Filament\Widgets\StatsOverviewWidget as BaseWidget;
use Filament\Widgets\StatsOverviewWidget\Stat;
use Modules\PortalControl\Queries\TenantPortalMetricsQuery;

class PortalOverviewStatsWidget extends BaseWidget
{
    protected function getStats(): array
    {
        $tenant = filament()->getTenant();
        if (! $tenant instanceof Tenant) {
            return [];
        }

        $stats = app(TenantPortalMetricsQuery::class)->fetch($tenant);

        return [
            Stat::make('Remaining Quota', "{$stats->remainingQuota} / {$stats->totalQuota}")
                ->description("{$stats->enabledRoutesCount} enabled country route(s)")
                ->color($stats->remainingQuota > 0 ? 'success' : 'danger'),
            Stat::make('Payment Holds & Booked', "{$stats->awaitingPaymentCount} awaiting · {$stats->bookedCount} booked")
                ->description("{$stats->reservedQuota} reserved · {$stats->usedQuota} deducted")
                ->color('warning'),
            Stat::make('Agency Staff Seats', "{$stats->activeStaffCount} / {$stats->maxSeats}")
                ->description('Active staff in workspace')
                ->color('primary'),
            Stat::make('Console Sessions', (string) $stats->activeWorkerSessionsCount)
                ->description('Active Operator Console tokens')
                ->color($stats->activeWorkerSessionsCount > 0 ? 'success' : 'gray'),
        ];
    }
}
