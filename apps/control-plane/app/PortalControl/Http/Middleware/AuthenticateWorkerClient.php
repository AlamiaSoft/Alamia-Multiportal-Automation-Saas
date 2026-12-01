<?php

namespace App\PortalControl\Http\Middleware;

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

        if (! $worker->isActive()) {
            return response()->json([
                'error_code' => 'WORKER_REVOKED',
                'message' => 'Worker token has been revoked.',
            ], 403);
        }

        $worker->forceFill(['last_seen_at' => now()])->save();
        $request->attributes->set('worker_client', $worker);

        return $next($request);
    }
}
