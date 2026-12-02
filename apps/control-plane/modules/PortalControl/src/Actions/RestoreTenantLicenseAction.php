<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use Alamia\Core\Tenant\Models\Tenant;
use Carbon\CarbonInterface;

class RestoreTenantLicenseAction
{
    /**
     * Restore a tenant's license to active (and optionally extend subscription expiry).
     */
    public function execute(Tenant $tenant, ?CarbonInterface $subscriptionEndsAt = null): Tenant
    {
        $settings = $tenant->settings ?? [];
        unset($settings['license_revoked_reason']);

        $updates = [
            'status' => 'active',
            'settings' => $settings,
        ];

        if ($subscriptionEndsAt !== null) {
            $updates['subscription_ends_at'] = $subscriptionEndsAt;
        } elseif ($tenant->subscription_ends_at !== null && $tenant->subscription_ends_at->isPast()) {
            // Clear past expiry so restored license does not remain immediately expired.
            $updates['subscription_ends_at'] = null;
        }

        $tenant->update($updates);

        return $tenant->fresh();
    }
}
