<?php

namespace App\Filament\Resources\PortalControl;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Resources\PortalControl\Pages\ManageRouteQuotas;
use App\PortalControl\Models\CountryPlaybook;
use App\PortalControl\Models\RouteQuota;
use BackedEnum;
use Filament\Actions\DeleteAction;
use Filament\Actions\EditAction;
use Filament\Forms\Components\DateTimePicker;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\Textarea;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Resources\Resource;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\IconColumn;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use UnitEnum;

class RouteQuotaResource extends Resource
{
    protected static ?string $model = RouteQuota::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedTicket;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Control';

    protected static ?string $navigationLabel = 'Agency Quotas';

    protected static ?int $navigationSort = 1;

    public static function form(Schema $schema): Schema
    {
        return $schema->components([
            Select::make('tenant_id')
                ->label('Agency (Tenant)')
                ->options(fn () => Tenant::query()->orderBy('name')->pluck('name', 'id'))
                ->searchable()
                ->required(),
            Select::make('route_code')
                ->label('Country / Route')
                ->options(fn () => CountryPlaybook::query()->orderBy('route_code')->pluck('title', 'route_code')->all() ?: [
                    'vfs-pk-jp' => 'Japan (vfs-pk-jp)',
                    'vfs-pk-nl' => 'Netherlands (vfs-pk-nl)',
                    'vfs-pk-hu' => 'Hungary (vfs-pk-hu)',
                    'vfs-pk-at' => 'Austria (vfs-pk-at)',
                ])
                ->searchable()
                ->required(),
            TextInput::make('quota_total')
                ->label('Total Allowed Bookings (N)')
                ->numeric()
                ->minValue(0)
                ->default(10)
                ->required(),
            Toggle::make('enabled')
                ->label('Route Enabled')
                ->default(true),
            DateTimePicker::make('expires_at')
                ->label('Quota Expiry (Optional)'),
            Textarea::make('notes')
                ->label('Admin Notes')
                ->rows(2)
                ->columnSpanFull(),
        ]);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->columns([
                TextColumn::make('tenant_id')->label('Agency')->searchable()->sortable(),
                TextColumn::make('route_code')->label('Route')->badge()->color('info')->searchable()->sortable(),
                IconColumn::make('enabled')->boolean()->sortable(),
                TextColumn::make('quota_total')->label('Total')->sortable(),
                TextColumn::make('quota_used')->label('Booked')->color('success')->sortable(),
                TextColumn::make('quota_reserved')->label('Reserved')->color('warning')->sortable(),
                TextColumn::make('remaining')
                    ->label('Remaining')
                    ->state(fn (RouteQuota $r): int => $r->remaining())
                    ->badge()
                    ->color(fn (int $state): string => $state > 0 ? 'success' : 'danger'),
                TextColumn::make('expires_at')->dateTime()->placeholder('No expiry')->sortable(),
            ])
            ->recordActions([
                EditAction::make(),
                DeleteAction::make(),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageRouteQuotas::route('/'),
        ];
    }
}
