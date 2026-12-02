<?php

declare(strict_types=1);

namespace Modules\PortalControl\Database\Seeders;

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Seeder;
use Modules\PortalControl\Actions\UpsertTenantStaffAction;
use Modules\PortalControl\DTOs\TenantStaffInput;

class KamalExpressStaffSeeder extends Seeder
{
    public function run(UpsertTenantStaffAction $upsertStaff): void
    {
        $tenant = Tenant::find('kamal-express');
        if (! $tenant) {
            return;
        }

        $owner = $upsertStaff->execute($tenant, new TenantStaffInput(
            tenantId: $tenant->id,
            name: 'Zeeshan (KamalExpress Admin)',
            email: 'zeeshan@kamalexpress.local',
            password: 'password',
            role: 'admin',
            status: 'active',
            isOwner: true,
        ));

        $upsertStaff->execute($tenant, new TenantStaffInput(
            tenantId: $tenant->id,
            name: 'KamalExpress Booking Staff',
            email: 'staff@kamalexpress.local',
            password: 'password',
            role: 'operator',
            status: 'active',
            isOwner: false,
            invitedByUserId: $owner->user_id,
        ));
    }
}
