<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;

class InitializeTenancyForFilament
{
    public function handle(Request $request, Closure $next)
    {
        if (filament()->getTenant()) {
            $tenant = filament()->getTenant();
            if (function_exists('setPermissionsTeamId')) {
                setPermissionsTeamId($tenant->id);
            }

            if (function_exists('tenancy') && (bool) config('tenancy.separate_databases', false)) {
                $dbDriver = config('database.default');
                $tenantDbName = config('tenancy.database.prefix', 'tenant')
                    .$tenant->id
                    .config('tenancy.database.suffix', '');
                $hasSeparateTenantDb = $dbDriver !== 'sqlite' || file_exists(database_path($tenantDbName));

                if ($hasSeparateTenantDb && (! tenancy()->initialized || tenancy()->tenant->id !== $tenant->id)) {
                    tenancy()->initialize($tenant);
                }
            }
        }

        return $next($request);
    }
}
