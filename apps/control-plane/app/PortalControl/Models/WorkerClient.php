<?php

namespace App\PortalControl\Models;

use Alamia\Core\Tenant\Models\Tenant;
use App\Models\User;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Support\Str;

class WorkerClient extends Model
{
    public const REASON_FORCE_LOGOUT = 'force_logout';

    public const REASON_USER_LOGOUT = 'user_logout';

    public const REASON_SUPERSEDED = 'superseded';

    public const REASON_STAFF_DISABLED = 'staff_disabled';

    public const REASON_ADMIN_REVOKED = 'admin_revoked';

    protected $table = 'portal_worker_clients';

    protected $fillable = [
        'tenant_id',
        'user_id',
        'name',
        'device_label',
        'token_hash',
        'token_prefix',
        'status',
        'revoked_reason',
        'revoked_at',
        'allowed_routes',
        'last_seen_at',
    ];

    protected $hidden = [
        'token_hash',
    ];

    protected $casts = [
        'allowed_routes' => 'array',
        'last_seen_at' => 'datetime',
        'revoked_at' => 'datetime',
    ];

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class, 'user_id');
    }

    public function leases(): HasMany
    {
        return $this->hasMany(BookingLease::class, 'worker_client_id');
    }

    public function isActive(): bool
    {
        return $this->status === 'active';
    }

    public function isInteractiveSession(): bool
    {
        return $this->user_id !== null;
    }

    public function terminationLabel(): string
    {
        if ($this->isActive()) {
            return 'Active Session';
        }

        return match ($this->revoked_reason) {
            self::REASON_FORCE_LOGOUT => 'Forced Logout',
            self::REASON_USER_LOGOUT => 'Signed Out',
            self::REASON_SUPERSEDED => 'Replaced by New Login',
            self::REASON_STAFF_DISABLED => 'Staff Login Disabled',
            self::REASON_ADMIN_REVOKED => 'Token Revoked',
            default => 'Revoked',
        };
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
        ?int $userId = null,
    ): array {
        $plaintext = 'alm_wk_'.Str::random(40);
        $client = static::create([
            'tenant_id' => $tenantId,
            'user_id' => $userId,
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
