<?php

namespace App\Filament\Tenant\Pages;

use Alamia\Core\Kernel\Experience\Adapters\FilamentAdapter;
use App\Filament\Tenant\Widgets\PortalOverviewStatsWidget;
use Filament\Pages\Dashboard as BaseDashboard;
use Filament\Widgets\AccountWidget;

class TenantDashboard extends BaseDashboard
{
    protected static \BackedEnum|string|null $navigationIcon = 'heroicon-o-home';

    protected static ?string $title = 'Agency Overview';

    public function getWidgets(): array
    {
        return array_merge([
            PortalOverviewStatsWidget::class,
            AccountWidget::class,
        ], FilamentAdapter::getWidgets('tenant'));
    }
}
