<?php

declare(strict_types=1);

namespace Modules\PortalControl\DTOs;

final readonly class TenantOverviewStats
{
    public function __construct(
        public int $activeStaffCount,
        public int $maxSeats,
        public int $enabledRoutesCount,
        public int $totalQuota,
        public int $usedQuota,
        public int $reservedQuota,
        public int $remainingQuota,
        public int $awaitingPaymentCount,
        public int $bookedCount,
        public int $activeWorkerSessionsCount,
    ) {}
}
