<?php

namespace App\PortalControl\Http\Controllers;

use Alamia\Core\Authorization\Models\SuperAdmin;
use Alamia\Core\Tenant\Models\Tenant;
use App\Models\User;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Hash;

class WorkerTokenController
{
    /**
     * Exchange verified operator/super-admin credentials for a tenant-scoped worker bearer token.
     */
    public function issue(Request $request): JsonResponse
    {
        $validated = $request->validate([
            'email' => ['required', 'email', 'max:255'],
            'password' => ['required', 'string', 'max:255'],
            'tenant_id' => ['nullable', 'string', 'max:64'],
            'worker_name' => ['nullable', 'string', 'max:120'],
            'device_label' => ['nullable', 'string', 'max:120'],
        ]);

        $email = strtolower(trim((string) $validated['email']));
        $user = User::where('email', $email)->first();

        if (! $user || ! Hash::check((string) $validated['password'], (string) $user->password)) {
            return response()->json([
                'ok' => false,
                'error_code' => 'INVALID_CREDENTIALS',
                'message' => 'Invalid Control Plane operator credentials.',
            ], 401);
        }

        $isSuperAdmin = SuperAdmin::where('email', $user->email)
            ->where('status', 'active')
            ->exists()
            || (method_exists($user, 'hasRole') && $user->hasRole('super_admin'));

        $requestedTenantId = trim((string) ($validated['tenant_id'] ?? ''));
        $tenant = $this->resolveTenant($user, $isSuperAdmin, $requestedTenantId);

        if ($tenant instanceof JsonResponse) {
            return $tenant;
        }

        $licenseViolation = $tenant->licenseViolation();
        if ($licenseViolation !== null) {
            return response()->json([
                'ok' => false,
                'error_code' => $licenseViolation['error_code'],
                'message' => $licenseViolation['message'],
            ], 403);
        }

        $workerName = trim((string) ($validated['worker_name'] ?? '')) ?: "{$user->name} Console";
        $deviceLabel = trim((string) ($validated['device_label'] ?? '')) ?: ($request->ip() ?: 'operator-console');

        // Supersede previous active tokens for this same staff user on the same device so stale sessions do not accumulate
        WorkerClient::query()
            ->where('tenant_id', $tenant->id)
            ->where('user_id', $user->id)
            ->where('device_label', $deviceLabel)
            ->where('status', 'active')
            ->update([
                'status' => 'revoked',
                'revoked_reason' => WorkerClient::REASON_SUPERSEDED,
                'revoked_at' => now(),
            ]);

        [$worker, $plaintextToken] = WorkerClient::issue(
            tenantId: $tenant->id,
            name: $workerName,
            deviceLabel: $deviceLabel,
            userId: $user->id,
        );

        return response()->json([
            'ok' => true,
            'token' => $plaintextToken,
            'token_prefix' => $worker->token_prefix,
            'worker_id' => $worker->id,
            'worker_name' => $worker->name,
            'tenant_id' => $tenant->id,
            'tenant_name' => $tenant->name,
            'user_id' => $user->id,
            'user_name' => $user->name,
            'user_email' => $user->email,
        ], 201);
    }

    /**
     * Revoke the currently authenticated worker bearer token when an operator clicks Logout.
     */
    public function revokeCurrent(Request $request): JsonResponse
    {
        /** @var WorkerClient $worker */
        $worker = $request->attributes->get('worker_client');
        $worker->update([
            'status' => 'revoked',
            'revoked_reason' => WorkerClient::REASON_USER_LOGOUT,
            'revoked_at' => now(),
        ]);

        return response()->json([
            'ok' => true,
            'worker_id' => $worker->id,
            'status' => $worker->status,
        ]);
    }

    private function resolveTenant(User $user, bool $isSuperAdmin, string $requestedTenantId): Tenant|JsonResponse
    {
        if ($requestedTenantId !== '') {
            $tenant = Tenant::find($requestedTenantId);
            if (! $tenant) {
                return response()->json([
                    'ok' => false,
                    'error_code' => 'TENANT_NOT_FOUND',
                    'message' => "Tenant '{$requestedTenantId}' was not found.",
                ], 404);
            }

            $isMember = $user->tenants()
                ->where('tenants.id', $tenant->id)
                ->wherePivot('status', 'active')
                ->exists();

            if (! $isSuperAdmin && ! $isMember) {
                $isSuspendedMember = $user->tenants()
                    ->where('tenants.id', $tenant->id)
                    ->wherePivot('status', 'suspended')
                    ->exists();

                if ($isSuspendedMember) {
                    return response()->json([
                        'ok' => false,
                        'error_code' => 'STAFF_SUSPENDED',
                        'message' => 'Your staff login has been disabled by your agency administrator.',
                    ], 403);
                }

                return response()->json([
                    'ok' => false,
                    'error_code' => 'FORBIDDEN_TENANT',
                    'message' => 'Your account is not authorized for the requested tenant.',
                ], 403);
            }

            return $tenant;
        }

        $activeMemberships = $user->tenants()->wherePivot('status', 'active')->get();
        if ($activeMemberships->count() === 1) {
            return $activeMemberships->first();
        }
        if ($activeMemberships->count() > 1) {
            return response()->json([
                'ok' => false,
                'error_code' => 'TENANT_REQUIRED',
                'message' => 'Multiple workspaces available; select an agency.',
                'tenants' => $activeMemberships->map(fn (Tenant $t): array => ['id' => $t->id, 'name' => $t->name])->values()->all(),
            ], 422);
        }

        if (! $isSuperAdmin && $user->tenants()->wherePivot('status', 'suspended')->exists()) {
            return response()->json([
                'ok' => false,
                'error_code' => 'STAFF_SUSPENDED',
                'message' => 'Your staff login has been disabled by your agency administrator.',
            ], 403);
        }

        if ($isSuperAdmin) {
            $activeTenants = Tenant::query()
                ->whereIn('status', ['active', 'trial'])
                ->orderBy('name')
                ->get()
                ->filter(fn (Tenant $t): bool => $t->hasValidLicense())
                ->values();
            if ($activeTenants->count() === 1) {
                return $activeTenants->first();
            }

            return response()->json([
                'ok' => false,
                'error_code' => 'TENANT_REQUIRED',
                'message' => 'Multiple active agencies exist; select an agency to bind.',
                'tenants' => $activeTenants->map(fn (Tenant $t): array => ['id' => $t->id, 'name' => $t->name])->values()->all(),
            ], 422);
        }

        return response()->json([
            'ok' => false,
            'error_code' => 'FORBIDDEN_TENANT',
            'message' => 'No active workspace membership found for this account.',
        ], 403);
    }
}
