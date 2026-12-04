<?php

use App\PortalControl\Http\Middleware\AuthenticateWorkerClient;
use Illuminate\Support\Facades\Route;
use Modules\OtpGateway\Http\Controllers\OtpWebhookController;
use Modules\OtpGateway\Http\Controllers\PaymentCardController;

Route::prefix('v1')->group(function (): void {
    // Unified inbound webhook (Email via Cloudflare Worker / IMAP bridge; SMS via Android Gateway)
    Route::post('/webhooks/otp/inbound', [OtpWebhookController::class, 'inbound'])
        ->name('otpgateway.inbound');

    // Worker-authenticated per-mailbox lock, atomic single-use OTP retrieval, & authorized card lookup
    Route::middleware([AuthenticateWorkerClient::class])->group(function (): void {
        Route::post('/otp/acquire-slot', [OtpWebhookController::class, 'acquireSlot'])
            ->name('otpgateway.acquire');
        Route::post('/otp/release-slot', [OtpWebhookController::class, 'releaseSlot'])
            ->name('otpgateway.release');
        Route::get('/otp/latest', [OtpWebhookController::class, 'latest'])
            ->name('otpgateway.latest');
        Route::get('/payment-cards/authorized', [PaymentCardController::class, 'authorized'])
            ->name('otpgateway.payment_cards.authorized');
    });
});
