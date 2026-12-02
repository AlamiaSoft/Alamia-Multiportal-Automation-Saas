<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl\Pages;

use App\Filament\Tenant\Resources\PortalControl\TenantBookingLeaseResource;
use Filament\Resources\Pages\ListRecords;

class ListTenantBookingLeases extends ListRecords
{
    protected static string $resource = TenantBookingLeaseResource::class;
}
