<?php

return [
    'domains_path' => env('ALAMIA_DOMAINS_PATH', base_path('../../domains')),
    'mcp_admin_token' => env('ALAMIA_MCP_ADMIN_TOKEN', ''),
    'otp_webhook_secret' => env('ALAMIA_OTP_WEBHOOK_SECRET', ''),
    'otp_ttl_seconds' => (int) env('ALAMIA_OTP_TTL_SECONDS', 180),
    'otp_lock_ttl_seconds' => (int) env('ALAMIA_OTP_LOCK_TTL_SECONDS', 60),
    'otp_min_email_cooldown_seconds' => (int) env('ALAMIA_OTP_MIN_EMAIL_COOLDOWN_SECONDS', 120),
    'lease_ttl_minutes' => (int) env('ALAMIA_LEASE_TTL_MINUTES', 25),
];
