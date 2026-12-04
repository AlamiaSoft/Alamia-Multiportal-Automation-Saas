<?php

namespace Modules\OtpGateway\Models;

use Alamia\Core\Tenant\Models\Tenant;
use App\PortalControl\Models\BookingLease;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class OtpMessage extends Model
{
    protected $table = 'portal_otp_messages';

    protected $fillable = [
        'tenant_id',
        'channel',
        'recipient',
        'sender',
        'subject',
        'detected_route_code',
        'detected_portal_url',
        'otp_purpose',
        'card_last4',
        'otp_code_encrypted',
        'received_at',
        'expires_at',
        'consumed_at',
        'consumed_by_lease_id',
    ];

    protected $hidden = [
        'otp_code_encrypted',
    ];

    protected $casts = [
        'otp_code_encrypted' => 'encrypted',
        'received_at' => 'datetime',
        'expires_at' => 'datetime',
        'consumed_at' => 'datetime',
    ];

    public function maskedStatus(): string
    {
        if ($this->consumed_at !== null) {
            return 'CONSUMED';
        }
        if ($this->expires_at !== null && $this->expires_at->isPast()) {
            return 'EXPIRED';
        }

        return 'AVAILABLE';
    }

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function consumedLease(): BelongsTo
    {
        return $this->belongsTo(BookingLease::class, 'consumed_by_lease_id', 'id');
    }

    public function safePlaintextOtp(): ?string
    {
        try {
            $code = trim((string) $this->otp_code_encrypted);

            return $code !== '' ? $code : null;
        } catch (\Throwable) {
            return null;
        }
    }

    public function maskedOtp(): string
    {
        $code = $this->safePlaintextOtp();
        if ($code === null) {
            return 'Unavailable';
        }

        if (strlen($code) <= 2) {
            return str_repeat('•', strlen($code));
        }

        return str_repeat('•', strlen($code) - 2).substr($code, -2);
    }
}
