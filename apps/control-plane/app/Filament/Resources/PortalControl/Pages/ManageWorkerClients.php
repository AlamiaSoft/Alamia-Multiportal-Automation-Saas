<?php

namespace App\Filament\Resources\PortalControl\Pages;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Resources\PortalControl\WorkerClientResource;
use App\PortalControl\Models\WorkerClient;
use Filament\Actions\Action;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ListRecords;

class ManageWorkerClients extends ListRecords
{
    protected static string $resource = WorkerClientResource::class;

    protected function getHeaderActions(): array
    {
        return [
            Action::make('issueToken')
                ->label('Issue Operator Token')
                ->schema([
                    Select::make('tenant_id')
                        ->label('Agency (Tenant)')
                        ->options(fn () => Tenant::query()->orderBy('name')->pluck('name', 'id'))
                        ->searchable()
                        ->required(),
                    TextInput::make('name')
                        ->label('Operator Name')
                        ->placeholder('Zeeshan Operator Console')
                        ->required(),
                    TextInput::make('device_label')
                        ->label('Device Label')
                        ->placeholder('zeeshan-pc-1'),
                ])
                ->action(function (array $data): void {
                    [, $plaintext] = WorkerClient::issue(
                        tenantId: (string) $data['tenant_id'],
                        name: (string) $data['name'],
                        deviceLabel: (string) ($data['device_label'] ?? ''),
                    );

                    Notification::make()
                        ->title('Worker Token Issued (Copy Once)')
                        ->body("ALAMIA_WORKER_API_TOKEN={$plaintext}")
                        ->success()
                        ->persistent()
                        ->send();
                }),
        ];
    }
}
