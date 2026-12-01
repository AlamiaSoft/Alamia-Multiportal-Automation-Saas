<?php

namespace App\Filament\Resources\PortalControl;

use App\Filament\Resources\PortalControl\Pages\ManageWorkerClients;
use App\PortalControl\Models\WorkerClient;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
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
            ->columns([
                TextColumn::make('tenant_id')->label('Agency')->searchable()->sortable(),
                TextColumn::make('name')->label('Operator / Console')->searchable(),
                TextColumn::make('device_label')->label('Device')->placeholder('—'),
                TextColumn::make('token_prefix')->label('Token Prefix')->fontFamily('mono'),
                TextColumn::make('status')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'active' ? 'success' : 'danger'),
                TextColumn::make('last_seen_at')->dateTime()->placeholder('Never')->sortable(),
            ])
            ->recordActions([
                Action::make('toggleStatus')
                    ->label(fn (WorkerClient $record): string => $record->status === 'active' ? 'Revoke' : 'Reactivate')
                    ->color(fn (WorkerClient $record): string => $record->status === 'active' ? 'danger' : 'success')
                    ->requiresConfirmation()
                    ->action(function (WorkerClient $record): void {
                        $record->update([
                            'status' => $record->status === 'active' ? 'revoked' : 'active',
                        ]);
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
