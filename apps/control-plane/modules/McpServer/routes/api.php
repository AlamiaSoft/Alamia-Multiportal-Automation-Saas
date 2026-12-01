<?php

use Illuminate\Support\Facades\Route;
use Modules\McpServer\Http\Controllers\McpServerController;

Route::prefix('v1')->group(function (): void {
    Route::post('/mcp', [McpServerController::class, 'handle'])->name('mcpserver.handle');
});
