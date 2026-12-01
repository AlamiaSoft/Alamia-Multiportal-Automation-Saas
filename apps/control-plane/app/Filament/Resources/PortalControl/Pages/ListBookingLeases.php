<?php

namespace App\Filament\Resources\PortalControl\Pages;

use App\Filament\Resources\PortalControl\BookingLeaseResource;
use Filament\Resources\Pages\ListRecords;

class ListBookingLeases extends ListRecords
{
    protected static string $resource = BookingLeaseResource::class;
}
