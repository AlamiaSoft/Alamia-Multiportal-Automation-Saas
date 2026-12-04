<?php

declare(strict_types=1);

namespace Modules\OtpGateway\Http\Controllers;

use App\Http\Controllers\Controller;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Log;
use Modules\OtpGateway\Models\PaymentCard;

class PaymentCardController extends Controller
{
    public function authorized(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');
        $routeCode = $request->query('route_code') ? trim((string) $request->query('route_code')) : null;

        $cards = PaymentCard::query()
            ->where('tenant_id', $worker->tenant_id)
            ->where('is_active', true)
            ->where('auto_pay_enabled', true)
            ->orderByDesc('id')
            ->get();

        /** @var PaymentCard|null $matched */
        $matched = $cards->first(fn (PaymentCard $card): bool => $card->isAuthorizedForRoute($routeCode));

        if (! $matched) {
            return response()->json([
                'ok' => false,
                'error_code' => 'NO_AUTHORIZED_CARD',
                'message' => 'No active auto-pay authorized card configured for this route.',
            ], 404);
        }

        Log::info('Authorized payment card dispatched to worker', [
            'tenant_id' => $worker->tenant_id,
            'worker_client_id' => $worker->id,
            'card_id' => $matched->id,
            'card_last4' => $matched->card_last4,
            'route_code' => $routeCode,
        ]);

        return response()->json([
            'ok' => true,
            'card' => [
                'id' => $matched->id,
                'label' => $matched->label,
                'card_last4' => $matched->card_last4,
                'registered_phone' => $matched->registered_phone,
                'bank_name' => $matched->bank_name,
                'cardholder_name' => $matched->cardholder_name ?: 'Cardholder',
                'card_number' => (string) $matched->card_number_encrypted,
                'expiry_month' => str_pad((string) $matched->expiry_month_encrypted, 2, '0', STR_PAD_LEFT),
                'expiry_year' => (string) $matched->expiry_year_encrypted,
                'cvv' => (string) $matched->cvv_encrypted,
            ],
        ]);
    }
}
