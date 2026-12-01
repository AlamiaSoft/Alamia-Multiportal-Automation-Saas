<?php

use Illuminate\Support\Facades\Route;
use Modules\McpServer\Http\Controllers\McpServerController;

Route::resource('mcpservers', McpServerController::class)->names('mcpserver');
