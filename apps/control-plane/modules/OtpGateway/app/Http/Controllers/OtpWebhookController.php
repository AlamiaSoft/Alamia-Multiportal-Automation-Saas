<?php

namespace Modules\OtpGateway\Http\Controllers;

use App\Http\Controllers\Controller;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Modules\OtpGateway\Services\OtpIngestionService;

class OtpWebhookController extends Controller
{
    public function __construct(private readonly OtpIngestionService $otpService) {}

    public function inbound(Request $request): JsonResponse
    {
        $expectedSecret = trim((string) (config('otpgateway.webhook_secret') ?: config('portal_control.otp_webhook_secret', '')));
        $providedSecret = trim((string) ($request->header('X-Alamia-Webhook-Secret') ?: $request->bearerToken() ?: ''));

        if ($expectedSecret === '' || ! hash_equals($expectedSecret, $providedSecret)) {
            return response()->json([
                'ok' => false,
                'error_code' => 'INVALID_WEBHOOK_SECRET',
                'message' => 'Unauthorized OTP webhook request.',
            ], 401);
        }

        $validated = $request->validate([
            'tenant_id' => ['nullable', 'string', 'max:64'],
            'channel' => ['nullable', 'string', 'in:email,sms'],
            'recipient' => ['required', 'string', 'max:180'],
            'sender' => ['nullable', 'string', 'max:180'],
            'subject' => ['nullable', 'string', 'max:255'],
            'body' => ['nullable', 'string', 'max:8000'],
            'text' => ['nullable', 'string', 'max:8000'],
            'message' => ['nullable', 'string', 'max:8000'],
            'otp_code' => ['nullable', 'string', 'max:12'],
            'route_code' => ['nullable', 'string', 'max:64'],
            'received_at' => ['nullable', 'string', 'max:64'],
        ]);

        $res = $this->otpService->ingestInbound($validated);
        if (! ($res['ok'] ?? false)) {
            return response()->json($res, (int) ($res['http_status'] ?? 422));
        }

        return response()->json($res, 201);
    }

    public function acquireSlot(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        $validated = $request->validate([
            'recipient' => ['required', 'string', 'max:180'],
            'route_code' => ['required', 'string', 'max:64'],
            'lease_id' => ['nullable', 'string', 'max:64'],
            'bypass_cooldown' => ['nullable', 'boolean'],
        ]);

        $res = $this->otpService->acquireSlot(
            $worker,
            $validated['recipient'],
            $validated['route_code'],
            $validated['lease_id'] ?? null,
            (bool) ($validated['bypass_cooldown'] ?? false),
        );

        return response()->json($res, (int) ($res['http_status'] ?? 200));
    }

    public function releaseSlot(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        $validated = $request->validate([
            'recipient' => ['required', 'string', 'max:180'],
            'lease_id' => ['nullable', 'string', 'max:64'],
            'apply_cooldown' => ['nullable', 'boolean'],
        ]);

        $res = $this->otpService->releaseSlot(
            $worker,
            $validated['recipient'],
            $validated['lease_id'] ?? null,
            (bool) ($validated['apply_cooldown'] ?? true),
        );

        return response()->json($res);
    }

    public function latest(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        $recipient = (string) ($request->query('recipient') ?: $request->query('account_id') ?: '');
        if (trim($recipient) === '') {
            return response()->json([
                'ok' => false,
                'error_code' => 'MISSING_RECIPIENT',
                'message' => 'Query parameter recipient (or account_id) is required.',
            ], 422);
        }

        $consumed = $this->otpService->consumeLatest(
            $worker,
            $recipient,
            $request->query('route_code') ? (string) $request->query('route_code') : null,
            $request->query('since') ? (string) $request->query('since') : null,
            $request->query('channel') ? (string) $request->query('channel') : null,
            $request->query('lease_id') ? (string) $request->query('lease_id') : null,
        );

        if ($consumed === null) {
            return response()->json([
                'ok' => false,
                'error_code' => 'OTP_NOT_READY',
                'message' => 'No matching unexpired OTP available yet.',
            ], 404);
        }

        return response()->json(array_merge(['ok' => true], $consumed));
    }
}
