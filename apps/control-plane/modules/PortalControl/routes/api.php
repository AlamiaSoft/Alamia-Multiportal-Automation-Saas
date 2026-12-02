<?php

use Illuminate\Support\Facades\Route;
use Modules\PortalControl\Http\Controllers\PortalControlController;

Route::middleware(['auth:sanctum'])->prefix('v1')->group(function () {
    Route::apiResource('portalcontrols', PortalControlController::class)->names('portalcontrol');
});
