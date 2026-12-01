<?php

use Illuminate\Support\Facades\Route;
use Modules\OtpGateway\Http\Controllers\OtpGatewayController;

Route::resource('otpgateways', OtpGatewayController::class)->names('otpgateway');
