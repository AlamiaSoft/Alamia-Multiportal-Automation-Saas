<?php

namespace App\PortalControl\Models;

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class RouteQuota extends Model
{
    protected $table = 'portal_route_quotas';

    protected $fillable = [
        'tenant_id',
        'route_code',
        'enabled',
        'quota_total',
        'quota_reserved',
        'quota_used',
        'expires_at',
        'notes',
    ];

    protected $casts = [
        'enabled' => 'boolean',
        'quota_total' => 'integer',
        'quota_reserved' => 'integer',
        'quota_used' => 'integer',
        'expires_at' => 'datetime',
    ];

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function remaining(): int
    {
        return max(0, $this->quota_total - $this->quota_used - $this->quota_reserved);
    }

    public function isExpired(): bool
    {
        return $this->expires_at !== null && $this->expires_at->isPast();
    }
}
