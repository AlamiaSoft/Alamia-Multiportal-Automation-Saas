<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\PortalControl\Pages\ManageTenantWorkerSessions;
use App\PortalControl\Models\WorkerClient;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Notifications\Notification;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use Modules\PortalControl\Actions\ToggleWorkerSessionStatusAction;
use UnitEnum;

class TenantWorkerSessionResource extends Resource
{
    protected static ?string $model = WorkerClient::class;

    protected static ?string $tenantOwnershipRelationshipName = 'tenant';

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedKey;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Operations';

    protected static ?string $navigationLabel = 'Console Sessions';

    protected static ?string $slug = 'worker-sessions';

    protected static ?int $navigationSort = 3;

    public static function canCreate(): bool
    {
        return false;
    }

    public static function canViewAny(): bool
    {
        $user = auth()->user();
        $tenant = filament()->getTenant();

        return $user instanceof \App\Models\User
            && $tenant instanceof Tenant
            && $user->isTenantAdmin($tenant);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('id', 'desc')
            ->poll('5s')
            ->columns([
                TextColumn::make('user.name')->label('Staff User')->placeholder('Provisioned Token')->searchable(),
                TextColumn::make('user.email')->label('Staff Email')->placeholder('—')->searchable(),
                TextColumn::make('name')->label('Console Label')->searchable(),
                TextColumn::make('device_label')->label('Device')->placeholder('—'),
                TextColumn::make('token_prefix')->label('Token Prefix')->fontFamily('mono'),
                TextColumn::make('status')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'active' ? 'success' : 'danger'),
                TextColumn::make('termination')
                    ->label('Session State')
                    ->state(fn (WorkerClient $record): string => $record->terminationLabel())
                    ->badge()
                    ->color(fn (WorkerClient $record): string => $record->isActive() ? 'success' : 'gray'),
                TextColumn::make('created_at')->label('Signed In At')->dateTime()->sortable(),
                TextColumn::make('last_seen_at')->label('Last Active')->dateTime()->placeholder('Never')->sortable(),
            ])
            ->filters([
                SelectFilter::make('status')
                    ->options([
                        'active' => 'Active',
                        'revoked' => 'Logged Out / Revoked',
                    ])
                    ->default('active'),
            ])
            ->recordActions([
                Action::make('forceLogout')
                    ->label('Force Logout')
                    ->color('danger')
                    ->visible(fn (WorkerClient $record): bool => $record->isActive())
                    ->requiresConfirmation()
                    ->modalDescription('Immediately logs out this Operator Console. The staff user can sign in again unless you disable their login under Staff Accounts.')
                    ->action(function (WorkerClient $record): void {
                        $tenant = filament()->getTenant();
                        if (! $tenant instanceof Tenant) {
                            return;
                        }
                        app(ToggleWorkerSessionStatusAction::class)->execute($tenant->id, $record);
                        Notification::make()->title('Console session forced logged out')->success()->send();
                    }),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageTenantWorkerSessions::route('/'),
        ];
    }
}
