<?php

namespace App\PortalControl\Models;

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Support\Str;

class WorkerClient extends Model
{
    protected $table = 'portal_worker_clients';

    protected $fillable = [
        'tenant_id',
        'name',
        'device_label',
        'token_hash',
        'token_prefix',
        'status',
        'allowed_routes',
        'last_seen_at',
    ];

    protected $hidden = [
        'token_hash',
    ];

    protected $casts = [
        'allowed_routes' => 'array',
        'last_seen_at' => 'datetime',
    ];

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function leases(): HasMany
    {
        return $this->hasMany(BookingLease::class, 'worker_client_id');
    }

    public function isActive(): bool
    {
        return $this->status === 'active';
    }

    public function allowsRoute(string $routeCode): bool
    {
        if (empty($this->allowed_routes)) {
            return true;
        }

        return in_array($routeCode, $this->allowed_routes, true)
            || in_array('*', $this->allowed_routes, true);
    }

    /**
     * Mint a new opaque worker bearer token. Returns [WorkerClient, plaintextToken].
     * Plaintext token is shown once and never stored in DB.
     */
    public static function issue(
        string $tenantId,
        string $name,
        string $deviceLabel = '',
        ?array $allowedRoutes = null,
    ): array {
        $plaintext = 'alm_wk_'.Str::random(40);
        $client = static::create([
            'tenant_id' => $tenantId,
            'name' => $name,
            'device_label' => $deviceLabel,
            'token_hash' => hash('sha256', $plaintext),
            'token_prefix' => substr($plaintext, 0, 14),
            'status' => 'active',
            'allowed_routes' => $allowedRoutes,
        ]);

        return [$client, $plaintext];
    }

    public static function findByPlaintextToken(string $plaintext): ?self
    {
        $trimmed = trim($plaintext);
        if ($trimmed === '') {
            return null;
        }

        return static::where('token_hash', hash('sha256', $trimmed))->first();
    }
}
