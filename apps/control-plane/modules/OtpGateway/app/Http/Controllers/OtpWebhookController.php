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

        $raw = $request->all();

        $channel = strtolower(trim((string) ($raw['channel'] ?? '')));
        if ($channel !== 'email') {
            // Default non-email / Android SMS gateway payloads to 'sms' unless explicitly email
            if ($channel === '' && (isset($raw['recipient']) && str_contains((string) $raw['recipient'], '@'))) {
                $channel = 'email';
            } else {
                $channel = in_array($channel, ['sms', 'mobile', 'android', ''], true) ? 'sms' : $channel;
            }
        }
        if (! in_array($channel, ['email', 'sms'], true)) {
            $channel = 'sms';
        }

        $recipient = trim((string) (
            $request->query('recipient')
            ?: ($raw['recipient'] ?? null)
            ?: ($raw['to'] ?? null)
            ?: ($raw['receiver'] ?? null)
            ?: ($raw['phone'] ?? null)
            ?: ($raw['sim'] ?? null)
            ?: ($channel === 'sms' ? 'android_sms_gateway' : '')
        ));

        $sender = trim((string) ($raw['sender'] ?? $raw['from'] ?? $raw['address'] ?? ''));
        $subject = trim((string) ($raw['subject'] ?? $raw['title'] ?? ''));

        $body = '';
        foreach (['body', 'text', 'message', 'msg', 'content', 'sms', 'sms_body', 'sms_text'] as $key) {
            if (! empty($raw[$key]) && is_string($raw[$key])) {
                $body = $raw[$key];
                break;
            }
        }
        if ($body === '') {
            // Fallback: inspect any string field in the payload (handles custom Android app templates)
            $parts = [];
            array_walk_recursive($raw, function ($val) use (&$parts): void {
                if (is_string($val) && trim($val) !== '') {
                    $parts[] = trim($val);
                }
            });
            $body = implode("\n", $parts);
        }

        if ($recipient === '') {
            \Illuminate\Support\Facades\Log::error('OTP webhook 422: recipient missing', ['keys' => array_keys($raw)]);

            return response()->json([
                'ok' => false,
                'error_code' => 'RECIPIENT_REQUIRED',
                'message' => 'The recipient field is required.',
            ], 422);
        }

        $tenantIdInput = $request->query('tenant_id') ?: ($raw['tenant_id'] ?? null);
        $cardLast4Input = $request->query('card_last4') ?: ($raw['card_last4'] ?? null);
        $purposeInput = $request->query('otp_purpose') ?: ($raw['otp_purpose'] ?? null);

        $normalized = [
            'tenant_id' => $tenantIdInput !== null ? substr(trim((string) $tenantIdInput), 0, 64) : null,
            'channel' => $channel,
            'recipient' => substr($recipient, 0, 180),
            'sender' => substr($sender, 0, 180),
            'subject' => substr($subject, 0, 255),
            'body' => substr($body, 0, 8000),
            'otp_code' => isset($raw['otp_code']) ? substr(trim((string) $raw['otp_code']), 0, 12) : null,
            'route_code' => isset($raw['route_code']) ? substr(trim((string) $raw['route_code']), 0, 64) : null,
            'card_last4' => $cardLast4Input !== null ? substr(trim((string) $cardLast4Input), 0, 16) : null,
            'otp_purpose' => $purposeInput !== null ? substr(trim((string) $purposeInput), 0, 32) : null,
            'received_at' => isset($raw['received_at']) ? substr(trim((string) $raw['received_at']), 0, 64) : null,
        ];

        $res = $this->otpService->ingestInbound($normalized);
        if (! ($res['ok'] ?? false)) {
            \Illuminate\Support\Facades\Log::error('OTP webhook 422: extraction failed', [
                'channel' => $channel,
                'keys' => array_keys($raw),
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
        $cardLast4 = $request->query('card_last4') ? (string) $request->query('card_last4') : null;
        $purpose = $request->query('purpose') ? (string) $request->query('purpose') : null;

        if (trim($recipient) === '' && trim((string) $cardLast4) === '') {
            return response()->json([
                'ok' => false,
                'error_code' => 'MISSING_RECIPIENT',
                'message' => 'Query parameter recipient (or account_id / card_last4) is required.',
            ], 422);
        }

        $consumed = $this->otpService->consumeLatest(
            $worker,
            $recipient,
            $request->query('route_code') ? (string) $request->query('route_code') : null,
            $request->query('since') ? (string) $request->query('since') : null,
            $request->query('channel') ? (string) $request->query('channel') : null,
            $request->query('lease_id') ? (string) $request->query('lease_id') : null,
            $cardLast4,
            $purpose,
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
