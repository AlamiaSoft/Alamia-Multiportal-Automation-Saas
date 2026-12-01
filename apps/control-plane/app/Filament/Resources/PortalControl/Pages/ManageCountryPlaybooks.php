<?php

namespace App\Filament\Resources\PortalControl\Pages;

use App\Filament\Resources\PortalControl\CountryPlaybookResource;
use App\PortalControl\Services\PlaybookSyncService;
use Filament\Actions\Action;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ManageRecords;

class ManageCountryPlaybooks extends ManageRecords
{
    protected static string $resource = CountryPlaybookResource::class;

    protected function getHeaderActions(): array
    {
        return [
            Action::make('syncNow')
                ->label('Sync Playbooks from Domains')
                ->color('primary')
                ->action(function (PlaybookSyncService $service): void {
                    $synced = $service->syncFromDomains();
                    Notification::make()
                        ->title('Playbooks Synchronized')
                        ->body('Synced: '.implode(', ', $synced))
                        ->success()
                        ->send();
                }),
        ];
    }
}
