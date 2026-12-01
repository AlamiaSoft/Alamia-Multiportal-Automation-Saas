<?php

namespace Modules\OtpGateway\Models;

use Illuminate\Database\Eloquent\Model;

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
}
