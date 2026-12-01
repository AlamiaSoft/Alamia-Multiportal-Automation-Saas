<?php

namespace App\PortalControl\Http\Controllers;

use App\PortalControl\Models\WorkerClient;
use App\PortalControl\Services\QuotaLeaseService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class LicenseQuotaController
{
    public function __construct(private readonly QuotaLeaseService $quotaService) {}

    public function status(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        return response()->json($this->quotaService->licenseStatus($worker));
    }

    public function authorizeBooking(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        $validated = $request->validate([
            'route_code' => ['required', 'string', 'max:64'],
            'center_code' => ['nullable', 'string', 'max:64'],
            'category_code' => ['nullable', 'string', 'max:120'],
            'sub_category_code' => ['nullable', 'string', 'max:180'],
            'idempotency_key' => ['nullable', 'string', 'max:128'],
            'applicant_hash' => ['nullable', 'string', 'max:64'],
            'metadata' => ['nullable', 'array'],
        ]);

        $res = $this->quotaService->authorizeBooking($worker, $validated);
        if (! ($res['ok'] ?? false)) {
            return response()->json([
                'ok' => false,
                'error_code' => $res['error_code'] ?? 'AUTHORIZATION_DENIED',
                'message' => $res['message'] ?? 'Booking authorization denied.',
                'remaining_quota' => $res['remaining_quota'] ?? 0,
            ], (int) ($res['http_status'] ?? 403));
        }

        $lease = $res['lease'];

        return response()->json([
            'ok' => true,
            'lease_id' => $lease->id,
            'status' => $lease->status,
            'route_code' => $lease->route_code,
            'expires_at' => $lease->expires_at?->toIso8601String(),
            'remaining_quota' => $res['remaining_quota'],
            'reused' => (bool) ($res['reused'] ?? false),
        ], (int) ($res['http_status'] ?? 201));
    }

    public function reportOutcome(Request $request, string $leaseId): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');

        $validated = $request->validate([
            'status' => ['required', 'string', 'max:32'],
            'portal_ref_no' => ['nullable', 'string', 'max:128'],
            'message' => ['nullable', 'string', 'max:500'],
            'metadata' => ['nullable', 'array'],
        ]);

        $res = $this->quotaService->reportOutcome($worker, $leaseId, $validated);
        if (! ($res['ok'] ?? false)) {
            return response()->json([
                'ok' => false,
                'error_code' => $res['error_code'] ?? 'REPORT_FAILED',
                'message' => $res['message'] ?? 'Could not update lease.',
            ], (int) ($res['http_status'] ?? 400));
        }

        $lease = $res['lease'];

        return response()->json([
            'ok' => true,
            'lease_id' => $lease->id,
            'status' => $lease->status,
            'portal_ref_no' => $lease->portal_ref_no,
            'remaining_quota' => $res['remaining_quota'],
            'quota_used' => $res['quota_used'],
            'quota_total' => $res['quota_total'],
        ]);
    }
}
