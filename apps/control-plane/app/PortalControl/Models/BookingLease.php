<?php

namespace App\PortalControl\Models;

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class BookingLease extends Model
{
    use HasUuids;

    public const STATUS_RESERVED = 'RESERVED';
    public const STATUS_AWAITING_PAYMENT = 'AWAITING_PAYMENT';
    public const STATUS_BOOKED = 'BOOKED';
    public const STATUS_FAILED = 'FAILED';
    public const STATUS_NO_SLOTS = 'NO_SLOTS';
    public const STATUS_CANCELLED = 'CANCELLED';
    public const STATUS_EXPIRED = 'EXPIRED';

    public const ACTIVE_HOLD_STATUSES = [
        self::STATUS_RESERVED,
        self::STATUS_AWAITING_PAYMENT,
    ];

    public const TERMINAL_RELEASE_STATUSES = [
        self::STATUS_FAILED,
        self::STATUS_NO_SLOTS,
        self::STATUS_CANCELLED,
        self::STATUS_EXPIRED,
    ];

    protected $table = 'portal_booking_leases';

    protected $keyType = 'string';

    public $incrementing = false;

    protected $fillable = [
        'tenant_id',
        'worker_client_id',
        'route_code',
        'center_code',
        'category_code',
        'sub_category_code',
        'idempotency_key',
        'applicant_hash',
        'status',
        'portal_ref_no',
        'reserved_at',
        'expires_at',
        'payment_stage_at',
        'completed_at',
        'metadata',
    ];

    protected $casts = [
        'reserved_at' => 'datetime',
        'expires_at' => 'datetime',
        'payment_stage_at' => 'datetime',
        'completed_at' => 'datetime',
        'metadata' => 'array',
    ];

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function workerClient(): BelongsTo
    {
        return $this->belongsTo(WorkerClient::class, 'worker_client_id');
    }
}
