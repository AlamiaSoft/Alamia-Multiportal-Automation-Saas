<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use Alamia\Core\Tenant\Models\Tenant;

class RevokeTenantLicenseAction
{
    /**
     * Suspend or cancel a tenant's commercial license (Root Admin governance only).
     */
    public function execute(Tenant $tenant, string $status = 'suspended', ?string $reason = null): Tenant
    {
        if (! in_array($status, ['suspended', 'cancelled'], true)) {
            throw new \InvalidArgumentException("Invalid license revocation status '{$status}'.");
        }

        $settings = $tenant->settings ?? [];
        $trimmedReason = trim((string) $reason);
        if ($trimmedReason !== '') {
            $settings['license_revoked_reason'] = $trimmedReason;
        } else {
            unset($settings['license_revoked_reason']);
        }

        $tenant->update([
            'status' => $status,
            'settings' => $settings,
        ]);

        return $tenant->fresh();
    }
}
