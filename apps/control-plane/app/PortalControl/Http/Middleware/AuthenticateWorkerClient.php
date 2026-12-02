<?php

namespace App\PortalControl\Http\Middleware;

use Alamia\Core\Authorization\Models\SuperAdmin;
use App\Models\TenantMembership;
use App\PortalControl\Models\WorkerClient;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

class AuthenticateWorkerClient
{
    public function handle(Request $request, Closure $next): Response
    {
        $token = $request->bearerToken() ?: (string) $request->header('X-Alamia-Worker-Token', '');
        if ($token === '') {
            return response()->json([
                'error_code' => 'MISSING_WORKER_TOKEN',
                'message' => 'Authorization Bearer worker token is required.',
            ], 401);
        }

        $worker = WorkerClient::findByPlaintextToken($token);
        if (! $worker) {
            return response()->json([
                'error_code' => 'INVALID_WORKER_TOKEN',
                'message' => 'Worker token is invalid.',
            ], 401);
        }

        // 1. Commercial Agency License enforcement (Root Admin only: suspension, cancellation, expiry)
        $tenantViolation = $worker->tenant?->licenseViolation();
        if ($tenantViolation !== null) {
            return response()->json([
                'error_code' => $tenantViolation['error_code'],
                'message' => $tenantViolation['message'],
            ], 403);
        }

        // 2. Staff Login Status enforcement (Agency Admin / Owner can disable individual staff logins)
        if ($worker->user_id !== null) {
            $workerUser = $worker->user;
            $isSuperAdmin = $workerUser && (
                SuperAdmin::where('email', $workerUser->email)->where('status', 'active')->exists()
                || (method_exists($workerUser, 'hasRole') && $workerUser->hasRole('super_admin'))
            );
            $hasActiveMembership = $workerUser && TenantMembership::query()
                ->where('tenant_id', $worker->tenant_id)
                ->where('user_id', $worker->user_id)
                ->where('status', 'active')
                ->exists();

            if (! $isSuperAdmin && ! $hasActiveMembership) {
                return response()->json([
                    'error_code' => 'STAFF_SUSPENDED',
                    'message' => 'Your staff login has been disabled by your agency administrator.',
                ], 403);
            }
        }

        // 3. Session / Token Status enforcement (Force Logout vs static token revocation)
        if (! $worker->isActive()) {
            $isForceLogout = $worker->revoked_reason === WorkerClient::REASON_FORCE_LOGOUT;

            return response()->json([
                'error_code' => $isForceLogout ? 'SESSION_FORCE_LOGGED_OUT' : 'WORKER_REVOKED',
                'message' => $isForceLogout
                    ? 'Your console session was logged out by an administrator. Sign in again to continue.'
                    : 'Worker token has been revoked.',
            ], 403);
        }

        $worker->forceFill(['last_seen_at' => now()])->save();
        $request->attributes->set('worker_client', $worker);

        return $next($request);
    }
}
