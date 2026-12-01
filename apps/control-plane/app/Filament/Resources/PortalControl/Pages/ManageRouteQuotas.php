<?php

namespace App\Filament\Resources\PortalControl\Pages;

use App\Filament\Resources\PortalControl\RouteQuotaResource;
use Filament\Actions\CreateAction;
use Filament\Resources\Pages\ManageRecords;

class ManageRouteQuotas extends ManageRecords
{
    protected static string $resource = RouteQuotaResource::class;

    protected function getHeaderActions(): array
    {
        return [
            CreateAction::make()->label('Assign Country Quota'),
        ];
    }
}
