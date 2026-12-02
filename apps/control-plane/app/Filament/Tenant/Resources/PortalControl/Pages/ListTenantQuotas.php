<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl\Pages;

use App\Filament\Tenant\Resources\PortalControl\TenantQuotaResource;
use Filament\Resources\Pages\ListRecords;

class ListTenantQuotas extends ListRecords
{
    protected static string $resource = TenantQuotaResource::class;
}
