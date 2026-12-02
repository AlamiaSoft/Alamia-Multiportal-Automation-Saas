<?php

namespace App\PortalControl\Services;

use App\PortalControl\Models\BookingLease;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use Carbon\CarbonImmutable;
use Illuminate\Support\Facades\DB;

class QuotaLeaseService
{
    public function expireStaleReservedLeases(?string $tenantId = null, ?string $routeCode = null): int
    {
        return DB::transaction(function () use ($tenantId, $routeCode): int {
            $query = BookingLease::query()
                ->where('status', BookingLease::STATUS_RESERVED)
                ->whereNotNull('expires_at')
                ->where('expires_at', '<=', now());

            if ($tenantId !== null) {
                $query->where('tenant_id', $tenantId);
            }
            if ($routeCode !== null) {
                $query->where('route_code', $routeCode);
            }

            $expired = $query->lockForUpdate()->get();
            $count = 0;

            foreach ($expired as $lease) {
                $lease->status = BookingLease::STATUS_EXPIRED;
                $lease->completed_at = now();
                $lease->save();

                $quota = RouteQuota::query()
                    ->where('tenant_id', $lease->tenant_id)
                    ->where('route_code', $lease->route_code)
                    ->lockForUpdate()
                    ->first();

                if ($quota && $quota->quota_reserved > 0) {
                    $quota->quota_reserved = max(0, $quota->quota_reserved - 1);
                    $quota->save();
                }

                $count++;
            }

            return $count;
        });
    }

    public function licenseStatus(WorkerClient $worker): array
    {
        $this->expireStaleReservedLeases($worker->tenant_id);

        $tenant = $worker->tenant;
        $quotas = RouteQuota::query()
            ->where('tenant_id', $worker->tenant_id)
            ->orderBy('route_code')
            ->get()
            ->map(fn (RouteQuota $q): array => [
                'route_code' => $q->route_code,
                'enabled' => (bool) $q->enabled && ! $q->isExpired() && $worker->allowsRoute($q->route_code),
                'quota_total' => $q->quota_total,
                'quota_reserved' => $q->quota_reserved,
                'quota_used' => $q->quota_used,
                'remaining' => $q->remaining(),
                'expires_at' => $q->expires_at?->toIso8601String(),
            ])
            ->values()
            ->all();

        $staffUser = $worker->user;

        return [
            'tenant_id' => $worker->tenant_id,
            'tenant_name' => $tenant?->name ?? $worker->tenant_id,
            'tenant_active' => $tenant ? $tenant->isActive() : true,
            'license_status' => $tenant?->status ?? 'active',
            'license_valid' => $tenant ? $tenant->hasValidLicense() : true,
            'subscription_ends_at' => $tenant?->subscription_ends_at?->toIso8601String(),
            'worker_id' => $worker->id,
            'worker_name' => $worker->name,
            'worker_active' => $worker->isActive(),
            'user_id' => $worker->user_id,
            'user_name' => $staffUser?->name,
            'user_email' => $staffUser?->email,
            'quotas' => $quotas,
            'server_time' => now()->toIso8601String(),
        ];
    }

    /**
     * Atomically reserve 1 booking quota slot for (tenant, route_code).
     * Fail-closed if tenant license revoked/expired, route disabled/missing, or quota exhausted.
     */
    public function authorizeBooking(WorkerClient $worker, array $payload): array
    {
        $routeCode = trim((string) ($payload['route_code'] ?? ''));
        $idempotencyKey = trim((string) ($payload['idempotency_key'] ?? ''));

        $this->expireStaleReservedLeases($worker->tenant_id, $routeCode);

        return DB::transaction(function () use ($worker, $payload, $routeCode, $idempotencyKey): array {
            $tenant = $worker->tenant;
            $licenseViolation = $tenant?->licenseViolation();
            if ($licenseViolation !== null) {
                return [
                    'ok' => false,
                    'http_status' => 403,
                    'error_code' => $licenseViolation['error_code'],
                    'message' => $licenseViolation['message'],
                ];
            }

            if (! $worker->isActive()) {
                return [
                    'ok' => false,
                    'http_status' => 403,
                    'error_code' => 'WORKER_REVOKED',
                    'message' => 'Operator console credential has been revoked.',
                ];
            }

            if (! $worker->allowsRoute($routeCode)) {
                return [
                    'ok' => false,
                    'http_status' => 403,
                    'error_code' => 'ROUTE_NOT_ALLOWED',
                    'message' => "Operator credential is not authorized for route {$routeCode}.",
                ];
            }

            $quota = RouteQuota::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('route_code', $routeCode)
                ->lockForUpdate()
                ->first();

            if (! $quota || ! $quota->enabled || $quota->isExpired()) {
                return [
                    'ok' => false,
                    'http_status' => 403,
                    'error_code' => 'ROUTE_DISABLED',
                    'message' => "Booking quota is not enabled for route {$routeCode}.",
                ];
            }

            // Idempotent reuse of an existing active lease
            if ($idempotencyKey !== '') {
                $existing = BookingLease::query()
                    ->where('tenant_id', $worker->tenant_id)
                    ->where('idempotency_key', $idempotencyKey)
                    ->lockForUpdate()
                    ->first();

                if ($existing && in_array($existing->status, BookingLease::ACTIVE_HOLD_STATUSES, true)) {
                    return [
                        'ok' => true,
                        'http_status' => 200,
                        'lease' => $existing,
                        'remaining_quota' => $quota->remaining(),
                        'reused' => true,
                    ];
                }
            }

            if ($quota->remaining() < 1) {
                return [
                    'ok' => false,
                    'http_status' => 402,
                    'error_code' => 'QUOTA_EXCEEDED',
                    'message' => "No remaining booking quota for {$routeCode} (used {$quota->quota_used}/{$quota->quota_total}, reserved {$quota->quota_reserved}).",
                    'remaining_quota' => 0,
                ];
            }

            $quota->quota_reserved += 1;
            $quota->save();

            $now = CarbonImmutable::now();
            $ttlMinutes = max(5, (int) config('portal_control.lease_ttl_minutes', 25));

            $lease = BookingLease::create([
                'tenant_id' => $worker->tenant_id,
                'worker_client_id' => $worker->id,
                'route_code' => $routeCode,
                'center_code' => (string) ($payload['center_code'] ?? ''),
                'category_code' => (string) ($payload['category_code'] ?? ''),
                'sub_category_code' => (string) ($payload['sub_category_code'] ?? ''),
                'idempotency_key' => $idempotencyKey !== '' ? $idempotencyKey : null,
                'applicant_hash' => (string) ($payload['applicant_hash'] ?? ''),
                'status' => BookingLease::STATUS_RESERVED,
                'reserved_at' => $now,
                'expires_at' => $now->addMinutes($ttlMinutes),
                'metadata' => is_array($payload['metadata'] ?? null) ? $payload['metadata'] : [],
            ]);

            return [
                'ok' => true,
                'http_status' => 201,
                'lease' => $lease,
                'remaining_quota' => $quota->remaining(),
                'reused' => false,
            ];
        });
    }

    /**
     * Settle or advance a booking lease.
     * Quota is permanently deducted ONLY on BOOKED (successful payment completion).
     */
    public function reportOutcome(WorkerClient $worker, string $leaseId, array $payload): array
    {
        $newStatus = strtoupper(trim((string) ($payload['status'] ?? '')));
        $allowed = [
            BookingLease::STATUS_AWAITING_PAYMENT,
            BookingLease::STATUS_BOOKED,
            BookingLease::STATUS_FAILED,
            BookingLease::STATUS_NO_SLOTS,
            BookingLease::STATUS_CANCELLED,
        ];

        if (! in_array($newStatus, $allowed, true)) {
            return [
                'ok' => false,
                'http_status' => 422,
                'error_code' => 'INVALID_STATUS',
                'message' => "Unsupported lease status '{$newStatus}'.",
            ];
        }

        return DB::transaction(function () use ($worker, $leaseId, $payload, $newStatus): array {
            $lease = BookingLease::query()
                ->where('id', $leaseId)
                ->where('tenant_id', $worker->tenant_id)
                ->lockForUpdate()
                ->first();

            if (! $lease) {
                return [
                    'ok' => false,
                    'http_status' => 404,
                    'error_code' => 'LEASE_NOT_FOUND',
                    'message' => 'Booking lease not found for this agency.',
                ];
            }

            $quota = RouteQuota::query()
                ->where('tenant_id', $lease->tenant_id)
                ->where('route_code', $lease->route_code)
                ->lockForUpdate()
                ->first();

            $prevStatus = $lease->status;
            $portalRef = trim((string) ($payload['portal_ref_no'] ?? ''));
            if ($portalRef !== '') {
                $lease->portal_ref_no = $portalRef;
            }

            $meta = is_array($lease->metadata) ? $lease->metadata : [];
            if (is_array($payload['metadata'] ?? null)) {
                $meta = array_merge($meta, $payload['metadata']);
            }
            if (! empty($payload['message'])) {
                $meta['last_message'] = substr((string) $payload['message'], 0, 500);
            }
            $lease->metadata = $meta;

            if ($newStatus === BookingLease::STATUS_AWAITING_PAYMENT) {
                if ($prevStatus === BookingLease::STATUS_RESERVED) {
                    $lease->status = BookingLease::STATUS_AWAITING_PAYMENT;
                    $lease->payment_stage_at = now();
                    $lease->expires_at = now()->addMinutes(45);
                }
            } elseif ($newStatus === BookingLease::STATUS_BOOKED) {
                if (in_array($prevStatus, BookingLease::ACTIVE_HOLD_STATUSES, true)) {
                    if ($quota) {
                        $quota->quota_reserved = max(0, $quota->quota_reserved - 1);
                        $quota->quota_used += 1;
                        $quota->save();
                    }
                    $lease->status = BookingLease::STATUS_BOOKED;
                    $lease->completed_at = now();
                } elseif ($prevStatus !== BookingLease::STATUS_BOOKED) {
                    // Late confirmation after timeout/failure: consume 1 used slot directly
                    if ($quota) {
                        $quota->quota_used += 1;
                        $quota->save();
                    }
                    $lease->status = BookingLease::STATUS_BOOKED;
                    $lease->completed_at = now();
                }
            } else {
                // Terminal release (FAILED / NO_SLOTS / CANCELLED): release reservation without deducting quota_used
                if (in_array($prevStatus, BookingLease::ACTIVE_HOLD_STATUSES, true)) {
                    if ($quota) {
                        $quota->quota_reserved = max(0, $quota->quota_reserved - 1);
                        $quota->save();
                    }
                    $lease->status = $newStatus;
                    $lease->completed_at = now();
                }
            }

            $lease->save();

            return [
                'ok' => true,
                'http_status' => 200,
                'lease' => $lease,
                'remaining_quota' => $quota ? $quota->remaining() : 0,
                'quota_used' => $quota ? $quota->quota_used : 0,
                'quota_total' => $quota ? $quota->quota_total : 0,
            ];
        });
    }
}
