<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl\Pages;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\PortalControl\TenantWorkerSessionResource;
use Filament\Actions\Action;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ManageRecords;
use Modules\PortalControl\Actions\RevokeAllWorkerSessionsAction;

class ManageTenantWorkerSessions extends ManageRecords
{
    protected static string $resource = TenantWorkerSessionResource::class;

    protected function getHeaderActions(): array
    {
        return [
            Action::make('forceLogoutAll')
                ->label('Force Logout All Consoles')
                ->icon('heroicon-o-arrow-right-on-rectangle')
                ->color('danger')
                ->requiresConfirmation()
                ->modalDescription('Immediately logs out every active Operator Console belonging to this agency.')
                ->action(function (): void {
                    $tenant = filament()->getTenant();
                    if (! $tenant instanceof Tenant) {
                        return;
                    }
                    $count = app(RevokeAllWorkerSessionsAction::class)->execute($tenant->id);
                    Notification::make()->title("Logged out {$count} active console session(s)")->success()->send();
                }),
        ];
    }
}
