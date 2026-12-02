<?php

namespace App\Filament\Resources\PortalControl;

use App\Filament\Resources\PortalControl\Pages\ManageWorkerClients;
use App\PortalControl\Models\WorkerClient;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use UnitEnum;

class WorkerClientResource extends Resource
{
    protected static ?string $model = WorkerClient::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedKey;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Control';

    protected static ?string $navigationLabel = 'Operator Tokens';

    protected static ?int $navigationSort = 3;

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('id', 'desc')
            ->poll('5s')
            ->columns([
                TextColumn::make('tenant_id')->label('Agency')->searchable()->sortable(),
                TextColumn::make('user.name')->label('Staff User')->placeholder('CLI / Service Token')->searchable(),
                TextColumn::make('name')->label('Operator / Console')->searchable(),
                TextColumn::make('device_label')->label('Device')->placeholder('—'),
                TextColumn::make('token_prefix')->label('Token Prefix')->fontFamily('mono'),
                TextColumn::make('status')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'active' ? 'success' : 'danger'),
                TextColumn::make('termination')
                    ->label('Session / Token State')
                    ->state(fn (WorkerClient $record): string => $record->terminationLabel())
                    ->badge()
                    ->color(fn (WorkerClient $record): string => $record->isActive() ? 'success' : 'gray'),
                TextColumn::make('created_at')->label('Issued At')->dateTime()->sortable(),
                TextColumn::make('last_seen_at')->dateTime()->placeholder('Never')->sortable(),
                TextColumn::make('revoked_at')->label('Ended At')->dateTime()->placeholder('—')->sortable(),
            ])
            ->filters([
                SelectFilter::make('status')
                    ->options([
                        'active' => 'Active Sessions / Tokens',
                        'revoked' => 'Logged Out / Revoked',
                    ]),
            ])
            ->recordActions([
                Action::make('forceLogout')
                    ->label('Force Logout')
                    ->color('danger')
                    ->visible(fn (WorkerClient $record): bool => $record->isActive() && $record->isInteractiveSession())
                    ->requiresConfirmation()
                    ->modalDescription('Immediately logs out this staff Operator Console session. The staff member can sign back in unless their login or agency license is suspended.')
                    ->action(function (WorkerClient $record): void {
                        $record->update([
                            'status' => 'revoked',
                            'revoked_reason' => WorkerClient::REASON_FORCE_LOGOUT,
                            'revoked_at' => now(),
                        ]);
                    }),
                Action::make('toggleStaticToken')
                    ->label(fn (WorkerClient $record): string => $record->isActive() ? 'Revoke Token' : 'Reactivate Token')
                    ->color(fn (WorkerClient $record): string => $record->isActive() ? 'danger' : 'success')
                    ->visible(fn (WorkerClient $record): bool => ! $record->isInteractiveSession())
                    ->requiresConfirmation()
                    ->modalDescription(fn (WorkerClient $record): string => $record->isActive()
                        ? 'Revokes this static CLI / service worker token.'
                        : 'Allows this static CLI / service worker token to authenticate again.')
                    ->action(function (WorkerClient $record): void {
                        if ($record->isActive()) {
                            $record->update([
                                'status' => 'revoked',
                                'revoked_reason' => WorkerClient::REASON_ADMIN_REVOKED,
                                'revoked_at' => now(),
                            ]);
                        } else {
                            $record->update([
                                'status' => 'active',
                                'revoked_reason' => null,
                                'revoked_at' => null,
                            ]);
                        }
                    }),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageWorkerClients::route('/'),
        ];
    }
}
