<?php

namespace Modules\OtpGateway\Models;

use Illuminate\Database\Eloquent\Model;

class OtpChannelLock extends Model
{
    protected $table = 'portal_otp_channel_locks';

    protected $fillable = [
        'tenant_id',
        'recipient',
        'route_code',
        'locked_by_lease_id',
        'requested_at',
        'locked_until',
        'cooldown_until',
    ];

    protected $casts = [
        'requested_at' => 'datetime',
        'locked_until' => 'datetime',
        'cooldown_until' => 'datetime',
    ];
}
