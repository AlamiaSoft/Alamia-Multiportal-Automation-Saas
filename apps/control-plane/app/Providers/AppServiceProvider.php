<?php

namespace App\Providers;

use App\PortalControl\Console\Commands\ExpireStaleLeasesCommand;
use App\PortalControl\Console\Commands\ProvisionPilotTenantCommand;
use App\PortalControl\Console\Commands\SyncPlaybooksCommand;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        //
    }

    public function boot(): void
    {
        if ($this->app->runningInConsole()) {
            $this->commands([
                SyncPlaybooksCommand::class,
                ExpireStaleLeasesCommand::class,
                ProvisionPilotTenantCommand::class,
            ]);
        }
    }
}
