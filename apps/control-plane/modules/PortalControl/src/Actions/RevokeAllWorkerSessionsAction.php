<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use App\PortalControl\Models\WorkerClient;

class RevokeAllWorkerSessionsAction
{
    /**
     * Force-logout all active Operator Console sessions (optionally scoped to a single tenant).
     */
    public function execute(?string $tenantId = null): int
    {
        $query = WorkerClient::query()->where('status', 'active');
        if ($tenantId !== null && $tenantId !== '') {
            $query->where('tenant_id', $tenantId);
        }

        return $query->update([
            'status' => 'revoked',
            'revoked_reason' => WorkerClient::REASON_FORCE_LOGOUT,
            'revoked_at' => now(),
        ]);
    }
}
