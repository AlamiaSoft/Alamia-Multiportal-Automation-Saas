<?php

return [
    'name' => 'OtpGateway',
    'webhook_secret' => env('ALAMIA_OTP_WEBHOOK_SECRET', ''),
    'ttl_seconds' => (int) env('ALAMIA_OTP_TTL_SECONDS', 180),
    'lock_ttl_seconds' => (int) env('ALAMIA_OTP_LOCK_TTL_SECONDS', 60),
    'min_email_cooldown_seconds' => (int) env('ALAMIA_OTP_MIN_EMAIL_COOLDOWN_SECONDS', 120),
];
