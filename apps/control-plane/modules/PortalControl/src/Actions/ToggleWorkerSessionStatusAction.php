<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use App\PortalControl\Models\WorkerClient;

class ToggleWorkerSessionStatusAction
{
    /**
     * Force-logout an active console session or toggle a provisioned CLI token within the tenant.
     */
    public function execute(string $tenantId, WorkerClient $worker): WorkerClient
    {
        if ($worker->tenant_id !== $tenantId) {
            abort(403, 'Cross-tenant worker modification denied.');
        }

        if ($worker->status === 'active') {
            $worker->update([
                'status' => 'revoked',
                'revoked_reason' => $worker->isInteractiveSession()
                    ? WorkerClient::REASON_FORCE_LOGOUT
                    : WorkerClient::REASON_ADMIN_REVOKED,
                'revoked_at' => now(),
            ]);
        } elseif (! $worker->isInteractiveSession()) {
            // Only provisioned CLI/service tokens (no human interactive user) may be re-enabled directly.
            $worker->update([
                'status' => 'active',
                'revoked_reason' => null,
                'revoked_at' => null,
            ]);
        }

        return $worker->fresh();
    }
}
