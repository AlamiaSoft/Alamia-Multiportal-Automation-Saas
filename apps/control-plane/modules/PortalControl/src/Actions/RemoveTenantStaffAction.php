<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use Alamia\Core\Tenant\Models\Tenant;
use App\Models\TenantMembership;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Support\Facades\DB;

class RemoveTenantStaffAction
{
    /**
     * Revoke the staff member's worker sessions and detach them from the tenant workspace.
     */
    public function execute(Tenant $tenant, TenantMembership $membership): void
    {
        if ($membership->tenant_id !== $tenant->id || $membership->is_owner) {
            return;
        }

        DB::transaction(function () use ($tenant, $membership): void {
            WorkerClient::query()
                ->where('tenant_id', $tenant->id)
                ->where('user_id', $membership->user_id)
                ->update(['status' => 'revoked']);

            if ($membership->user) {
                $tenant->removeMember($membership->user);
            } else {
                $membership->delete();
            }
        });
    }
}
