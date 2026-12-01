<?php

namespace App\Filament\Resources\PortalControl;

use App\Filament\Resources\PortalControl\Pages\ListBookingLeases;
use App\PortalControl\Models\BookingLease;
use BackedEnum;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use UnitEnum;

class BookingLeaseResource extends Resource
{
    protected static ?string $model = BookingLease::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedClipboardDocumentCheck;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Control';

    protected static ?string $navigationLabel = 'Booking Leases & Refs';

    protected static ?int $navigationSort = 2;

    public static function canCreate(): bool
    {
        return false;
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('created_at', 'desc')
            ->columns([
                TextColumn::make('tenant_id')->label('Agency')->searchable()->sortable(),
                TextColumn::make('route_code')->label('Route')->badge()->color('info')->sortable(),
                TextColumn::make('center_code')->label('Center')->searchable(),
                TextColumn::make('category_code')->label('Category')->limit(24),
                TextColumn::make('status')
                    ->badge()
                    ->color(fn (string $state): string => match ($state) {
                        'BOOKED' => 'success',
                        'AWAITING_PAYMENT' => 'warning',
                        'RESERVED' => 'info',
                        default => 'gray',
                    }),
                TextColumn::make('portal_ref_no')->label('Portal Ref (RequestRefNo)')->searchable()->copyable()->placeholder('—'),
                TextColumn::make('created_at')->label('Started')->dateTime()->sortable(),
                TextColumn::make('completed_at')->label('Settled')->dateTime()->placeholder('—'),
            ])
            ->filters([
                SelectFilter::make('status')->options([
                    'RESERVED' => 'Reserved',
                    'AWAITING_PAYMENT' => 'Awaiting Payment',
                    'BOOKED' => 'Booked (Paid)',
                    'NO_SLOTS' => 'No Slots',
                    'FAILED' => 'Failed',
                    'EXPIRED' => 'Expired',
                ]),
                SelectFilter::make('route_code')->options([
                    'vfs-pk-jp' => 'Japan (vfs-pk-jp)',
                    'vfs-pk-nl' => 'Netherlands (vfs-pk-nl)',
                    'vfs-pk-hu' => 'Hungary (vfs-pk-hu)',
                    'vfs-pk-at' => 'Austria (vfs-pk-at)',
                ]),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ListBookingLeases::route('/'),
        ];
    }
}
