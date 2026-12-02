<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use App\Models\TenantMembership;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Support\Facades\DB;

class ToggleStaffMembershipStatusAction
{
    /**
     * Toggle a staff member between active and suspended, revoking active worker sessions on suspension.
     */
    public function execute(TenantMembership $membership): TenantMembership
    {
        return DB::transaction(function () use ($membership): TenantMembership {
            $nextStatus = $membership->status === 'active' ? 'suspended' : 'active';
            $membership->update(['status' => $nextStatus]);

            if ($nextStatus === 'suspended') {
                WorkerClient::query()
                    ->where('tenant_id', $membership->tenant_id)
                    ->where('user_id', $membership->user_id)
                    ->where('status', 'active')
                    ->update([
                        'status' => 'revoked',
                        'revoked_reason' => WorkerClient::REASON_STAFF_DISABLED,
                        'revoked_at' => now(),
                    ]);
            }

            return $membership->fresh();
        });
    }
}
