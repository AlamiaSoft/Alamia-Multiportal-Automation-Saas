<?php

namespace App\Filament\Resources\PortalControl\Pages;

use App\Filament\Resources\PortalControl\OtpMessageResource;
use Filament\Resources\Pages\ListRecords;

class ListOtpMessages extends ListRecords
{
    protected static string $resource = OtpMessageResource::class;
}
