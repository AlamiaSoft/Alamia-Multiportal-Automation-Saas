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
            'recipient' => ['nullable', 'string', 'max:180'],
            'to' => ['nullable', 'string', 'max:180'],
            'receiver' => ['nullable', 'string', 'max:180'],
            'phone' => ['nullable', 'string', 'max:180'],
            'sim' => ['nullable', 'string', 'max:180'],
            'sender' => ['nullable', 'string', 'max:180'],
            'from' => ['nullable', 'string', 'max:180'],
            'subject' => ['nullable', 'string', 'max:255'],
            'body' => ['nullable', 'string', 'max:8000'],
            'text' => ['nullable', 'string', 'max:8000'],
            'message' => ['nullable', 'string', 'max:8000'],
            'msg' => ['nullable', 'string', 'max:8000'],
            'content' => ['nullable', 'string', 'max:8000'],
            'sms' => ['nullable', 'string', 'max:8000'],
            'otp_code' => ['nullable', 'string', 'max:12'],
            'route_code' => ['nullable', 'string', 'max:64'],
            'received_at' => ['nullable', 'string', 'max:64'],
        ]);

        // Normalize common Android SMS Forwarder app field names cleanly
        $channel = strtolower(trim((string) ($validated['channel'] ?? '')));
        if ($channel === '' && (! isset($validated['recipient']) || isset($validated['msg']) || isset($validated['sms']) || isset($validated['from']))) {
            $channel = 'sms';
        }
        $validated['channel'] = $channel !== '' ? $channel : 'email';
        $validated['recipient'] = $validated['recipient']
            ?? $validated['to']
            ?? $validated['receiver']
            ?? $validated['phone']
            ?? $validated['sim']
            ?? ($validated['channel'] === 'sms' ? 'android_sms_gateway' : '');
        $validated['sender'] = $validated['sender'] ?? $validated['from'] ?? '';
        $validated['body'] = $validated['body']
            ?? $validated['text']
            ?? $validated['message']
            ?? $validated['msg']
            ?? $validated['content']
            ?? $validated['sms']
            ?? '';

        if (trim((string) $validated['recipient']) === '') {
            return response()->json([
                'ok' => false,
                'error_code' => 'RECIPIENT_REQUIRED',
                'message' => 'The recipient field is required.',
            ], 422);
        }

        $res = $this->otpService->ingestInbound($validated);
        if (! ($res['ok'] ?? false)) {
            \Illuminate\Support\Facades\Log::warning('OTP webhook rejected (422)', [
                'channel' => $validated['channel'],
                'recipient' => $validated['recipient'],
                'keys' => array_keys($request->all()),
                'reason' => $res['message'] ?? 'unknown',
            ]);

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
