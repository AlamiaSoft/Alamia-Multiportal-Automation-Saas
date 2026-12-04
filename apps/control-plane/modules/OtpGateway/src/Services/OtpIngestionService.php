<?php

namespace Modules\OtpGateway\Services;

use App\PortalControl\Models\CountryPlaybook;
use App\PortalControl\Models\WorkerClient;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;
use Modules\OtpGateway\Models\OtpChannelLock;
use Modules\OtpGateway\Models\OtpMessage;
use Modules\OtpGateway\Models\PaymentCard;

class OtpIngestionService
{
    private const FALLBACK_ROUTE_HEADER_MAP = [
        'pak/en/jpn' => 'vfs-pk-jp',
        'pak/en/aut' => 'vfs-pk-at',
        'pak/en/nld' => 'vfs-pk-nl',
        'pak/en/hun' => 'vfs-pk-hu',
    ];

    public static function normalizeRecipient(string $raw): string
    {
        $val = trim($raw);
        if (str_contains($val, '@')) {
            return strtolower($val);
        }

        return preg_replace('/[\s\-()]+/', '', $val) ?? $val;
    }

    public function extractOtpCode(?string $explicitCode, string $body, string $subject = ''): ?string
    {
        if ($explicitCode !== null && preg_match('/^\d{4,8}$/', trim($explicitCode))) {
            return trim($explicitCode);
        }

        $combined = $subject."\n".$body;

        if (preg_match('/VFS\s+Global\s+is\s+(\d{6})\b/i', $combined, $m)) {
            return $m[1];
        }

        if (preg_match('/(?:one[\s\-]time[\s\-]password|OTP|verification\s+code|passcode|code)(?:\s*\([^)]*\))?[:\s#\-]*(?:is\s+)?(\d{4,8})\b/i', $combined, $m)) {
            return $m[1];
        }

        if (preg_match('/(?<![+\d])(\d{6})(?!\d)/', $combined, $m)) {
            return $m[1];
        }

        return null;
    }

    /**
     * Bank-agnostic extraction of the last 4 digits of a masked payment card.
     */
    public function extractCardLast4(?string $explicitCardLast4, string $body, string $subject = ''): ?string
    {
        if ($explicitCardLast4 !== null) {
            $digits = preg_replace('/\D+/', '', $explicitCardLast4) ?? '';
            if (strlen($digits) >= 4) {
                return substr($digits, -4);
            }
        }

        $combined = $subject."\n".$body;

        // Masked PAN formats: 4025*****7390, XXXX-7390, ****7390, XX7390, •••• 7390
        if (preg_match('/(?:\*{2,}|[Xx]{2,}|•{2,})[\s\-*Xx•]*(\d{4})\b/', $combined, $m)) {
            return $m[1];
        }

        // Explicit card wording: "card ending 7390", "card ending in 7390", "card no 7390", "card #7390"
        if (preg_match('/(?:card|a\/c|acct|account)\s*(?:no\.?|number|#)?\s*(?:ending(?:\s+in|\s+with)?|last\s*4(?:\s*digits)?|[:\s\-*Xx•]+)\s*(\d{4})\b/i', $combined, $m)) {
            return $m[1];
        }

        return null;
    }

    public function detectOtpPurpose(
        string $channel,
        string $body,
        string $subject = '',
        ?string $cardLast4 = null,
        ?string $detectedRoute = null,
        ?string $explicitPurpose = null,
    ): string {
        if ($explicitPurpose !== null && in_array($explicitPurpose, ['portal_login', 'payment_3ds'], true)) {
            return $explicitPurpose;
        }

        if ($channel === 'sms') {
            if ($cardLast4 !== null) {
                return 'payment_3ds';
            }

            if ($detectedRoute === null && preg_match('/\b(USD|PKR|EUR|GBP|AED|SAR|JPY|CAD|AUD|card|3DS|transaction|merchant|payment|purchase|pos|ecom)\b/i', $subject."\n".$body)) {
                return 'payment_3ds';
            }
        }

        return 'portal_login';
    }

    /**
     * Detect exact VFS country portal URL & route_code from email body.
     * Example: "Website: https://visa.vfsglobal.com/pak/en/jpn/" -> "vfs-pk-jp".
     */
    public function detectPortalRoute(string $body, ?string $explicitRouteCode = null): array
    {
        $detectedUrl = null;
        $detectedRoute = $explicitRouteCode ? trim($explicitRouteCode) : null;

        if (preg_match('#https?://visa\.vfsglobal\.com/([a-z]{3}/[a-z]{2}/[a-z]{3})/?#i', $body, $m)) {
            $detectedUrl = rtrim($m[0], '/').'/';
            $routeHeader = strtolower($m[1]);

            $playbook = CountryPlaybook::query()
                ->where('route_header', $routeHeader)
                ->first();

            if ($playbook) {
                $detectedRoute = $playbook->route_code;
            } elseif (isset(self::FALLBACK_ROUTE_HEADER_MAP[$routeHeader])) {
                $detectedRoute = self::FALLBACK_ROUTE_HEADER_MAP[$routeHeader];
            }
        }

        return [
            'detected_portal_url' => $detectedUrl,
            'detected_route_code' => $detectedRoute,
        ];
    }

    public function ingestInbound(array $payload): array
    {
        $channel = strtolower(trim((string) ($payload['channel'] ?? 'email')));
        if (! in_array($channel, ['email', 'sms'], true)) {
            $channel = 'email';
        }

        $recipient = self::normalizeRecipient((string) ($payload['recipient'] ?? ''));
        if ($recipient === '') {
            return ['ok' => false, 'http_status' => 422, 'message' => 'recipient is required.'];
        }

        $body = (string) ($payload['body'] ?? ($payload['text'] ?? ($payload['message'] ?? '')));
        $subject = (string) ($payload['subject'] ?? '');
        $otpCode = $this->extractOtpCode(
            isset($payload['otp_code']) ? (string) $payload['otp_code'] : null,
            $body,
            $subject
        );

        if ($otpCode === null) {
            return ['ok' => false, 'http_status' => 422, 'message' => 'No valid OTP code detected in payload.'];
        }

        $routeInfo = $this->detectPortalRoute(
            $body,
            isset($payload['route_code']) ? (string) $payload['route_code'] : null
        );

        $cardLast4 = $this->extractCardLast4(
            isset($payload['card_last4']) ? (string) $payload['card_last4'] : null,
            $body,
            $subject
        );

        $otpPurpose = $this->detectOtpPurpose(
            $channel,
            $body,
            $subject,
            $cardLast4,
            $routeInfo['detected_route_code'],
            isset($payload['otp_purpose']) ? (string) $payload['otp_purpose'] : null
        );

        $tenantId = trim((string) ($payload['tenant_id'] ?? ''));
        if ($tenantId === '') {
            $activeLock = OtpChannelLock::query()
                ->where('recipient', $recipient)
                ->orderByDesc('updated_at')
                ->first();
            $tenantId = $activeLock?->tenant_id ?? '';
        }
        if ($tenantId === '' && $channel === 'sms' && $recipient !== 'android_sms_gateway') {
            $tenantId = (string) (PaymentCard::query()
                ->where('registered_phone', $recipient)
                ->where('is_active', true)
                ->value('tenant_id') ?? '');
        }
        if ($tenantId === '') {
            $tenantId = 'kamal-express';
        }

        $receivedAt = ! empty($payload['received_at'])
            ? CarbonImmutable::parse((string) $payload['received_at'])
            : CarbonImmutable::now();

        $ttlSeconds = max(60, (int) (config('otpgateway.ttl_seconds') ?: config('portal_control.otp_ttl_seconds', 180)));
        if (preg_match('/(?:expire\s+in|valid\s+for(?:\s+next)?)\s+(\d+)\s*min/i', $body, $expMatch)) {
            $parsedMins = (int) $expMatch[1];
            if ($parsedMins >= 1 && $parsedMins <= 10) {
                $ttlSeconds = $parsedMins * 60;
            }
        }

        $record = OtpMessage::create([
            'tenant_id' => $tenantId,
            'channel' => $channel,
            'recipient' => $recipient,
            'sender' => substr(trim((string) ($payload['sender'] ?? '')), 0, 180),
            'subject' => substr(trim($subject), 0, 255),
            'detected_route_code' => $routeInfo['detected_route_code'],
            'detected_portal_url' => $routeInfo['detected_portal_url'],
            'otp_purpose' => $otpPurpose,
            'card_last4' => $cardLast4,
            'otp_code_encrypted' => $otpCode,
            'received_at' => $receivedAt,
            'expires_at' => $receivedAt->addSeconds($ttlSeconds),
        ]);

        return [
            'ok' => true,
            'http_status' => 201,
            'otp_id' => $record->id,
            'tenant_id' => $record->tenant_id,
            'channel' => $record->channel,
            'recipient' => $record->recipient,
            'detected_route_code' => $record->detected_route_code,
            'detected_portal_url' => $record->detected_portal_url,
            'otp_purpose' => $record->otp_purpose,
            'card_last4' => $record->card_last4,
            'expires_at' => $record->expires_at->toIso8601String(),
        ];
    }

    public function acquireSlot(
        WorkerClient $worker,
        string $recipient,
        string $routeCode,
        ?string $leaseId = null,
        bool $bypassCooldown = false,
    ): array {
        $norm = self::normalizeRecipient($recipient);
        if ($norm === '') {
            return ['acquired' => false, 'http_status' => 422, 'reason' => 'INVALID_RECIPIENT'];
        }

        return DB::transaction(function () use ($worker, $norm, $routeCode, $leaseId, $bypassCooldown): array {
            $now = CarbonImmutable::now();
            $lock = OtpChannelLock::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('recipient', $norm)
                ->lockForUpdate()
                ->first();

            if ($lock) {
                $sameLease = $leaseId !== null && $leaseId !== '' && $lock->locked_by_lease_id === $leaseId;

                if (! $sameLease && $lock->locked_until && $lock->locked_until->isFuture()) {
                    return [
                        'acquired' => false,
                        'http_status' => 409,
                        'reason' => 'LOCKED_BY_OTHER',
                        'retry_after_seconds' => max(1, (int) $now->diffInSeconds($lock->locked_until, false)),
                        'locked_route_code' => $lock->route_code,
                    ];
                }

                if (! $sameLease && ! $bypassCooldown && $lock->cooldown_until && $lock->cooldown_until->isFuture()) {
                    return [
                        'acquired' => false,
                        'http_status' => 429,
                        'reason' => 'EMAIL_COOLDOWN_ANTI_BLOCK',
                        'retry_after_seconds' => max(1, (int) $now->diffInSeconds($lock->cooldown_until, false)),
                        'message' => 'Email is in anti-throttle cooldown to avoid VFS 2h email block; rotate to another account or wait.',
                    ];
                }
            }

            $lockTtl = max(20, (int) (config('otpgateway.lock_ttl_seconds') ?: config('portal_control.otp_lock_ttl_seconds', 60)));

            $lock = OtpChannelLock::updateOrCreate(
                ['tenant_id' => $worker->tenant_id, 'recipient' => $norm],
                [
                    'route_code' => $routeCode,
                    'locked_by_lease_id' => $leaseId ?: null,
                    'requested_at' => $now,
                    'locked_until' => $now->addSeconds($lockTtl),
                ]
            );

            return [
                'acquired' => true,
                'http_status' => 200,
                'recipient' => $norm,
                'route_code' => $routeCode,
                'requested_at' => $lock->requested_at->toIso8601String(),
                'locked_until' => $lock->locked_until->toIso8601String(),
            ];
        });
    }

    public function releaseSlot(
        WorkerClient $worker,
        string $recipient,
        ?string $leaseId = null,
        bool $applyCooldown = true,
    ): array {
        $norm = self::normalizeRecipient($recipient);

        return DB::transaction(function () use ($worker, $norm, $leaseId, $applyCooldown): array {
            $lock = OtpChannelLock::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('recipient', $norm)
                ->lockForUpdate()
                ->first();

            if (! $lock) {
                return ['released' => true];
            }

            if ($leaseId && $lock->locked_by_lease_id && $lock->locked_by_lease_id !== $leaseId) {
                return ['released' => false, 'reason' => 'OWNED_BY_OTHER'];
            }

            $now = CarbonImmutable::now();
            $cooldownSec = max(0, (int) (config('otpgateway.min_email_cooldown_seconds') ?: config('portal_control.otp_min_email_cooldown_seconds', 120)));
            $lock->locked_until = $now;
            if ($applyCooldown && $cooldownSec > 0) {
                $lock->cooldown_until = $now->addSeconds($cooldownSec);
            }
            $lock->save();

            return [
                'released' => true,
                'cooldown_until' => $lock->cooldown_until?->toIso8601String(),
            ];
        });
    }

    public function consumeLatest(
        WorkerClient $worker,
        string $recipient,
        ?string $routeCode = null,
        ?string $since = null,
        ?string $channel = null,
        ?string $leaseId = null,
        ?string $cardLast4 = null,
        ?string $purpose = null,
    ): ?array {
        $norm = self::normalizeRecipient($recipient);
        $cleanCardLast4 = null;
        if ($cardLast4 !== null && $cardLast4 !== '') {
            $digits = preg_replace('/\D+/', '', $cardLast4) ?? '';
            if (strlen($digits) >= 4) {
                $cleanCardLast4 = substr($digits, -4);
            }
        }

        // If recipient was omitted for a 3DS card lookup, resolve registered_phone from PaymentCard registry
        if ($norm === '' && $cleanCardLast4 !== null) {
            $registeredCard = PaymentCard::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('card_last4', $cleanCardLast4)
                ->where('is_active', true)
                ->first();
            if ($registeredCard) {
                $norm = $registeredCard->registered_phone;
            }
        }

        if ($norm === '' && $cleanCardLast4 === null) {
            return null;
        }

        return DB::transaction(function () use ($worker, $norm, $routeCode, $since, $channel, $leaseId, $cleanCardLast4, $purpose): ?array {
            $query = OtpMessage::query()
                ->where('tenant_id', $worker->tenant_id)
                ->whereNull('consumed_at')
                ->where('expires_at', '>', now());

            if ($norm !== '') {
                $query->where('recipient', $norm);
            }

            if ($channel !== null && $channel !== '') {
                $query->where('channel', strtolower($channel));
            }

            if ($purpose !== null && $purpose !== '') {
                $query->where('otp_purpose', $purpose);
            }

            if ($cleanCardLast4 !== null) {
                $query->where(function ($q) use ($cleanCardLast4): void {
                    $q->where('card_last4', $cleanCardLast4)
                        ->orWhereNull('card_last4');
                });
                $query->orderByRaw('CASE WHEN card_last4 = ? THEN 0 ELSE 1 END', [$cleanCardLast4]);
            }

            if ($since !== null && $since !== '') {
                $sinceCutoff = CarbonImmutable::parse($since)->subSeconds(2);
                $query->where('received_at', '>=', $sinceCutoff);
            }

            if ($routeCode !== null && $routeCode !== '') {
                $query->where(function ($q) use ($routeCode): void {
                    $q->where('detected_route_code', $routeCode)
                        ->orWhereNull('detected_route_code');
                });
            }

            $msg = $query->orderByDesc('received_at')->lockForUpdate()->first();
            if (! $msg) {
                return null;
            }

            $msg->consumed_at = now();
            $msg->consumed_by_lease_id = $leaseId ?: null;
            $msg->save();

            $lockRecipient = $norm !== '' ? $norm : $msg->recipient;
            $lock = OtpChannelLock::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('recipient', $lockRecipient)
                ->lockForUpdate()
                ->first();

            if ($lock) {
                $cooldownSec = max(0, (int) (config('otpgateway.min_email_cooldown_seconds') ?: config('portal_control.otp_min_email_cooldown_seconds', 120)));
                $lock->locked_until = now();
                if ($cooldownSec > 0) {
                    $lock->cooldown_until = now()->addSeconds($cooldownSec);
                }
                $lock->save();
            }

            return [
                'otp_code' => $msg->otp_code_encrypted,
                'channel' => $msg->channel,
                'recipient' => $msg->recipient,
                'detected_route_code' => $msg->detected_route_code,
                'detected_portal_url' => $msg->detected_portal_url,
                'otp_purpose' => $msg->otp_purpose,
                'card_last4' => $msg->card_last4,
                'received_at' => $msg->received_at->toIso8601String(),
                'expires_at' => $msg->expires_at->toIso8601String(),
            ];
        });
    }
}
