<?php

use App\PortalControl\Http\Controllers\LicenseQuotaController;
use App\PortalControl\Http\Controllers\PlaybookApiController;
use App\PortalControl\Http\Middleware\AuthenticateWorkerClient;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->group(function (): void {
    Route::get('/health', function () {
        return response()->json([
            'status' => 'ok',
            'service' => 'alamia-control-plane',
            'timestamp' => now()->toIso8601String(),
        ]);
    });

    // Public-readable synced playbook metadata & CSV templates
    Route::get('/playbooks', [PlaybookApiController::class, 'index'])
        ->name('api.v1.playbooks.index');
    Route::get('/playbooks/{routeCode}', [PlaybookApiController::class, 'show'])
        ->name('api.v1.playbooks.show');
    Route::get('/playbooks/{routeCode}/template.csv', [PlaybookApiController::class, 'downloadCsv'])
        ->name('api.v1.playbooks.csv');

    // Worker-authenticated Quota & Lease APIs (OTP endpoints live in Modules\OtpGateway; MCP in Modules\McpServer)
    Route::middleware([AuthenticateWorkerClient::class])->group(function (): void {
        Route::get('/license/status', [LicenseQuotaController::class, 'status'])
            ->name('api.v1.license.status');
        Route::post('/bookings/authorize', [LicenseQuotaController::class, 'authorizeBooking'])
            ->name('api.v1.bookings.authorize');
        Route::post('/bookings/{leaseId}/report', [LicenseQuotaController::class, 'reportOutcome'])
            ->name('api.v1.bookings.report');
    });
});
