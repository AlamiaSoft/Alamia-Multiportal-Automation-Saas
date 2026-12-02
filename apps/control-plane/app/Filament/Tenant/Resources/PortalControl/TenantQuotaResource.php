<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl;

use App\Filament\Tenant\Resources\PortalControl\Pages\ListTenantQuotas;
use App\PortalControl\Models\RouteQuota;
use BackedEnum;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\IconColumn;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use UnitEnum;

class TenantQuotaResource extends Resource
{
    protected static ?string $model = RouteQuota::class;

    protected static ?string $tenantOwnershipRelationshipName = 'tenant';

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedTicket;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Operations';

    protected static ?string $navigationLabel = 'Available Quotas';

    protected static ?string $slug = 'quotas';

    protected static ?int $navigationSort = 1;

    public static function canCreate(): bool
    {
        return false;
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('route_code', 'asc')
            ->columns([
                TextColumn::make('route_code')->label('Country Route')->badge()->color('info')->searchable()->sortable(),
                IconColumn::make('enabled')->label('Enabled')->boolean()->sortable(),
                TextColumn::make('quota_total')->label('Total Allocated')->sortable(),
                TextColumn::make('quota_used')->label('Booked (Paid)')->color('success')->sortable(),
                TextColumn::make('quota_reserved')->label('In Payment Hold')->color('warning')->sortable(),
                TextColumn::make('remaining')
                    ->label('Remaining')
                    ->state(fn (RouteQuota $record): int => $record->remaining())
                    ->badge()
                    ->color(fn (int $state): string => $state > 0 ? 'success' : 'danger'),
                TextColumn::make('expires_at')->label('Expiry')->dateTime()->placeholder('No expiry')->sortable(),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ListTenantQuotas::route('/'),
        ];
    }
}
