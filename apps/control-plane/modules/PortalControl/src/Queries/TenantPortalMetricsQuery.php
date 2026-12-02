<?php

declare(strict_types=1);

namespace Modules\PortalControl\Queries;

use Alamia\Core\Tenant\Models\Tenant;
use App\PortalControl\Models\BookingLease;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use Modules\PortalControl\DTOs\TenantOverviewStats;

class TenantPortalMetricsQuery
{
    /**
     * Aggregate tenant-scoped staff, quota, booking lease, and active console session metrics.
     */
    public function fetch(Tenant $tenant): TenantOverviewStats
    {
        $quotas = RouteQuota::query()->where('tenant_id', $tenant->id)->get();
        $enabledRoutesCount = $quotas->where('enabled', true)->count();
        $totalQuota = (int) $quotas->sum('quota_total');
        $usedQuota = (int) $quotas->sum('quota_used');
        $reservedQuota = (int) $quotas->sum('quota_reserved');
        $remainingQuota = (int) $quotas->sum(fn (RouteQuota $q): int => $q->remaining());

        $awaitingPaymentCount = BookingLease::query()
            ->where('tenant_id', $tenant->id)
            ->where('status', BookingLease::STATUS_AWAITING_PAYMENT)
            ->count();

        $bookedCount = BookingLease::query()
            ->where('tenant_id', $tenant->id)
            ->where('status', BookingLease::STATUS_BOOKED)
            ->count();

        $activeWorkerSessionsCount = WorkerClient::query()
            ->where('tenant_id', $tenant->id)
            ->where('status', 'active')
            ->count();

        return new TenantOverviewStats(
            activeStaffCount: $tenant->activeMembersCount(),
            maxSeats: (int) ($tenant->max_seats ?? 10),
            enabledRoutesCount: $enabledRoutesCount,
            totalQuota: $totalQuota,
            usedQuota: $usedQuota,
            reservedQuota: $reservedQuota,
            remainingQuota: $remainingQuota,
            awaitingPaymentCount: $awaitingPaymentCount,
            bookedCount: $bookedCount,
            activeWorkerSessionsCount: $activeWorkerSessionsCount,
        );
    }
}
