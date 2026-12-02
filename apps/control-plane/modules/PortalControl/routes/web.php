<?php

use Illuminate\Support\Facades\Route;
use Modules\PortalControl\Http\Controllers\PortalControlController;

Route::resource('portalcontrols', PortalControlController::class)->names('portalcontrol');
