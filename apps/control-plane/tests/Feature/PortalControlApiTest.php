<?php

namespace Tests\Feature;

use Alamia\Core\Authorization\Models\SuperAdmin;
use Alamia\Core\Tenant\Models\Tenant;
use App\Models\User;
use App\PortalControl\Models\BookingLease;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Artisan;
use Modules\OtpGateway\Models\OtpMessage;
use Tests\TestCase;

class PortalControlApiTest extends TestCase
{
    use RefreshDatabase;

    private Tenant $tenant;

    private WorkerClient $worker;

    private string $workerToken;

    protected function setUp(): void
    {
        parent::setUp();

        config([
            'otpgateway.webhook_secret' => 'test-webhook-secret',
            'portal_control.otp_webhook_secret' => 'test-webhook-secret',
        ]);

        $this->tenant = Tenant::withoutEvents(fn () => Tenant::create([
            'id' => 'kamal-express',
            'name' => 'KamalExpress',
            'email' => 'ops@kamalexpress.test',
            'status' => 'active',
            'plan' => 'pilot',
        ]));

        RouteQuota::create([
            'tenant_id' => $this->tenant->id,
            'route_code' => 'vfs-pk-jp',
            'enabled' => true,
            'quota_total' => 2,
        ]);

        [$this->worker, $this->workerToken] = WorkerClient::issue(
            tenantId: $this->tenant->id,
            name: 'Zeeshan PC',
            deviceLabel: 'win11-office',
        );
    }

    public function test_worker_auth_rejects_missing_and_revoked_tokens(): void
    {
        $this->getJson('/api/v1/license/status')->assertStatus(401);
        $this->withToken('invalid-token')->getJson('/api/v1/license/status')->assertStatus(401);

        $this->worker->update(['status' => 'revoked']);
        $this->withToken($this->workerToken)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'WORKER_REVOKED');
    }

    public function test_fail_closed_quota_lease_lifecycle_and_success_only_deduction(): void
    {
        // Unconfigured route is denied fail-closed
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', ['route_code' => 'vfs-pk-nl'])
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'ROUTE_DISABLED');

        // Authorize booking #1 (idempotent)
        $auth1 = $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', [
                'route_code' => 'vfs-pk-jp',
                'center_code' => 'JPIA',
                'category_code' => 'SHORT_STAY',
                'sub_category_code' => 'Short Stay - Business',
                'idempotency_key' => 'client-101-attempt-1',
                'applicant_hash' => hash('sha256', 'synthetic-101'),
            ])
            ->assertStatus(201)
            ->assertJsonPath('remaining_quota', 1)
            ->json();

        // Retry with same idempotency_key reuses lease without double-reserving
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', [
                'route_code' => 'vfs-pk-jp',
                'idempotency_key' => 'client-101-attempt-1',
            ])
            ->assertStatus(200)
            ->assertJsonPath('lease_id', $auth1['lease_id'])
            ->assertJsonPath('reused', true)
            ->assertJsonPath('remaining_quota', 1);

        // Report AWAITING_PAYMENT -> stores RequestRefNo, does NOT increment quota_used yet
        $this->withToken($this->workerToken)
            ->postJson("/api/v1/bookings/{$auth1['lease_id']}/report", [
                'status' => 'AWAITING_PAYMENT',
                'portal_ref_no' => '1051202265',
            ])
            ->assertStatus(200)
            ->assertJsonPath('status', 'AWAITING_PAYMENT')
            ->assertJsonPath('portal_ref_no', '1051202265')
            ->assertJsonPath('quota_used', 0)
            ->assertJsonPath('remaining_quota', 1);

        // Authorize booking #2 -> now remaining = 0
        $auth2 = $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', [
                'route_code' => 'vfs-pk-jp',
                'center_code' => 'JPIA',
                'idempotency_key' => 'client-102-attempt-1',
            ])
            ->assertStatus(201)
            ->assertJsonPath('remaining_quota', 0)
            ->json();

        // Booking #3 blocked fail-closed with 402 QUOTA_EXCEEDED
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', [
                'route_code' => 'vfs-pk-jp',
                'idempotency_key' => 'client-103-attempt-1',
            ])
            ->assertStatus(402)
            ->assertJsonPath('error_code', 'QUOTA_EXCEEDED');

        // Booking #2 fails (NO_SLOTS) -> releases reservation cleanly, quota_used still 0
        $this->withToken($this->workerToken)
            ->postJson("/api/v1/bookings/{$auth2['lease_id']}/report", [
                'status' => 'NO_SLOTS',
            ])
            ->assertStatus(200)
            ->assertJsonPath('quota_used', 0)
            ->assertJsonPath('remaining_quota', 1);

        // Booking #1 payment succeeds (BOOKED) -> quota_used increments permanently to 1
        $this->withToken($this->workerToken)
            ->postJson("/api/v1/bookings/{$auth1['lease_id']}/report", [
                'status' => 'BOOKED',
                'portal_ref_no' => '1051202265',
            ])
            ->assertStatus(200)
            ->assertJsonPath('status', 'BOOKED')
            ->assertJsonPath('quota_used', 1)
            ->assertJsonPath('remaining_quota', 1);
    }

    public function test_stale_reserved_lease_expires_while_awaiting_payment_ref_is_preserved(): void
    {
        $reserved = $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', ['route_code' => 'vfs-pk-jp'])
            ->assertStatus(201)
            ->json();

        $awaiting = $this->withToken($this->workerToken)
            ->postJson('/api/v1/bookings/authorize', ['route_code' => 'vfs-pk-jp'])
            ->assertStatus(201)
            ->json();

        $this->withToken($this->workerToken)
            ->postJson("/api/v1/bookings/{$awaiting['lease_id']}/report", [
                'status' => 'AWAITING_PAYMENT',
                'portal_ref_no' => 'REF-AUDIT-999',
            ])
            ->assertStatus(200);

        BookingLease::where('id', $reserved['lease_id'])->update(['expires_at' => now()->subMinutes(5)]);
        BookingLease::where('id', $awaiting['lease_id'])->update(['expires_at' => now()->subMinutes(5)]);

        Artisan::call('alamia:expire-stale-leases');

        $this->assertEquals('EXPIRED', BookingLease::find($reserved['lease_id'])->status);
        $this->assertEquals('AWAITING_PAYMENT', BookingLease::find($awaiting['lease_id'])->status);
        $this->assertEquals(1, RouteQuota::where('route_code', 'vfs-pk-jp')->first()->remaining());
    }

    public function test_vfs_email_url_discriminator_separates_japan_and_austria_on_same_gmail(): void
    {
        $sharedGmail = 'zeeshan.shared@gmail.com';
        $austriaBody = 'Dear Applicant, The OTP for your application with VFS Global is 915717. The OTP will expire in 3 mins. Website: https://visa.vfsglobal.com/pak/en/aut/';
        $japanBody = 'Dear Applicant, The OTP for your application with VFS Global is 375197. The OTP will expire in 3 mins. Website: https://visa.vfsglobal.com/pak/en/jpn/';

        // Reject invalid secret
        $this->postJson('/api/v1/webhooks/otp/inbound', [
            'recipient' => $sharedGmail,
            'body' => $japanBody,
        ])->assertStatus(401);

        // Ingest Austria OTP
        $this->withHeader('X-Alamia-Webhook-Secret', 'test-webhook-secret')
            ->postJson('/api/v1/webhooks/otp/inbound', [
                'tenant_id' => $this->tenant->id,
                'channel' => 'email',
                'recipient' => $sharedGmail,
                'sender' => 'info@vfshelpline.com',
                'body' => $austriaBody,
            ])
            ->assertStatus(201)
            ->assertJsonPath('detected_route_code', 'vfs-pk-at')
            ->assertJsonPath('detected_portal_url', 'https://visa.vfsglobal.com/pak/en/aut/');

        // Ingest Japan OTP to the exact same Gmail
        $this->withHeader('X-Alamia-Webhook-Secret', 'test-webhook-secret')
            ->postJson('/api/v1/webhooks/otp/inbound', [
                'tenant_id' => $this->tenant->id,
                'channel' => 'email',
                'recipient' => $sharedGmail,
                'sender' => 'info@vfshelpline.com',
                'body' => $japanBody,
            ])
            ->assertStatus(201)
            ->assertJsonPath('detected_route_code', 'vfs-pk-jp')
            ->assertJsonPath('detected_portal_url', 'https://visa.vfsglobal.com/pak/en/jpn/');

        // Verify raw OTP is encrypted in DB (not plaintext)
        $rawEncrypted = OtpMessage::where('detected_route_code', 'vfs-pk-jp')->first()->getRawOriginal('otp_code_encrypted');
        $this->assertStringNotContainsString('375197', (string) $rawEncrypted);

        // Requesting Japan OTP returns ONLY 375197 (never Austria's 915717)
        $this->withToken($this->workerToken)
            ->getJson('/api/v1/otp/latest?recipient='.urlencode($sharedGmail).'&route_code=vfs-pk-jp')
            ->assertStatus(200)
            ->assertJsonPath('otp_code', '375197')
            ->assertJsonPath('detected_route_code', 'vfs-pk-jp');

        // Single-use: second Japan request gets 404 (and does NOT leak Austria's 915717!)
        $this->withToken($this->workerToken)
            ->getJson('/api/v1/otp/latest?recipient='.urlencode($sharedGmail).'&route_code=vfs-pk-jp')
            ->assertStatus(404);

        // Austria OTP is still intact and consumed cleanly by Austria worker
        $this->withToken($this->workerToken)
            ->getJson('/api/v1/otp/latest?recipient='.urlencode($sharedGmail).'&route_code=vfs-pk-at')
            ->assertStatus(200)
            ->assertJsonPath('otp_code', '915717');
    }

    public function test_sms_channel_and_per_mailbox_anti_block_lock(): void
    {
        // Android SMS Gateway inbound test
        $this->withHeader('X-Alamia-Webhook-Secret', 'test-webhook-secret')
            ->postJson('/api/v1/webhooks/otp/inbound', [
                'tenant_id' => $this->tenant->id,
                'channel' => 'sms',
                'recipient' => '+92 300 1234567',
                'body' => 'Your verification code is 654321 for portal login.',
            ])
            ->assertStatus(201)
            ->assertJsonPath('channel', 'sms')
            ->assertJsonPath('recipient', '+923001234567');

        $this->withToken($this->workerToken)
            ->getJson('/api/v1/otp/latest?recipient=%2B923001234567&channel=sms')
            ->assertStatus(200)
            ->assertJsonPath('otp_code', '654321');

        // Generic 3DS card payment SMS (multiple bank formats: "(OTP) is XXXXXX" & "XXXXXX is your ... passcode")
        $this->withHeader('X-Alamia-Webhook-Secret', 'test-webhook-secret')
            ->postJson('/api/v1/webhooks/otp/inbound', [
                'tenant_id' => $this->tenant->id,
                'channel' => 'sms',
                'recipient' => '+92 300 9876543',
                'sender' => 'BANK-3DS',
                'body' => 'Your One-Time-Password (OTP) is 438125 for USD 14.59 using Card 4025*****7390 at Merchant. Valid for next 3 minutes.',
            ])
            ->assertStatus(201)
            ->assertJsonPath('channel', 'sms')
            ->assertJsonPath('recipient', '+923009876543');

        $this->withToken($this->workerToken)
            ->getJson('/api/v1/otp/latest?recipient=%2B923009876543&channel=sms')
            ->assertStatus(200)
            ->assertJsonPath('otp_code', '438125');

        // Android SMS Forwarder app payload aliases (from + msg, uppercase channel, or custom keys)
        $this->withHeader('X-Alamia-Webhook-Secret', 'test-webhook-secret')
            ->postJson('/api/v1/webhooks/otp/inbound', [
                'channel' => 'SMS',
                'from' => '8558',
                'sms_text' => 'Your One-Time-Password (OTP) is 771122 for card transaction. Valid for next 3 minutes.',
            ])
            ->assertStatus(201)
            ->assertJsonPath('channel', 'sms')
            ->assertJsonPath('recipient', 'android_sms_gateway');

        // Per-mailbox lock + 2h anti-throttle cooldown test
        $email = 'jp.account1@gmail.com';
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/otp/acquire-slot', [
                'recipient' => $email,
                'route_code' => 'vfs-pk-jp',
                'lease_id' => 'lease-a',
            ])
            ->assertStatus(200)
            ->assertJsonPath('acquired', true);

        // Competing booking gets 409 LOCKED_BY_OTHER
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/otp/acquire-slot', [
                'recipient' => $email,
                'route_code' => 'vfs-pk-jp',
                'lease_id' => 'lease-b',
            ])
            ->assertStatus(409)
            ->assertJsonPath('reason', 'LOCKED_BY_OTHER');

        // Release slot with cooldown -> competing booking gets 429 EMAIL_COOLDOWN_ANTI_BLOCK
        $this->withToken($this->workerToken)
            ->postJson('/api/v1/otp/release-slot', [
                'recipient' => $email,
                'lease_id' => 'lease-a',
                'apply_cooldown' => true,
            ])
            ->assertStatus(200)
            ->assertJsonPath('released', true);

        $this->withToken($this->workerToken)
            ->postJson('/api/v1/otp/acquire-slot', [
                'recipient' => $email,
                'route_code' => 'vfs-pk-jp',
                'lease_id' => 'lease-b',
            ])
            ->assertStatus(429)
            ->assertJsonPath('reason', 'EMAIL_COOLDOWN_ANTI_BLOCK');
    }

    public function test_playbook_sync_and_api_endpoints(): void
    {
        $exitCode = Artisan::call('alamia:sync-playbooks', [
            '--domains-path' => realpath(base_path('../../domains')),
        ]);
        $this->assertEquals(0, $exitCode);

        $this->getJson('/api/v1/playbooks')
            ->assertStatus(200)
            ->assertJsonFragment(['route_code' => 'vfs-pk-jp', 'rollout_status' => 'LIVE']);

        $this->getJson('/api/v1/playbooks/vfs-pk-jp')
            ->assertStatus(200)
            ->assertJsonPath('route_header', 'pak/en/jpn');

        $this->get('/api/v1/playbooks/vfs-pk-jp/template.csv')
            ->assertStatus(200)
            ->assertSee('vfs-pk-jp,JPIA,SHORT_STAY,Short Stay - Business');

        // Live Browser Playbooks & PWA manifest
        $this->get('/playbooks')
            ->assertStatus(200)
            ->assertSee('Alamia Live Country Playbooks')
            ->assertSee('vfs-pk-jp')
            ->assertSee('manifest.webmanifest');

        $this->get('/playbooks/vfs-pk-jp')
            ->assertStatus(200)
            ->assertSee('Japan (VFS Global Pakistan)')
            ->assertSee('JPIA')
            ->assertSee('SHORT_STAY')
            ->assertSee('E2E_VERIFIED');
    }

    public function test_worker_token_exchange_issues_valid_token_for_super_admin_and_tenant_member(): void
    {
        $admin = User::factory()->create([
            'email' => 'admin@alamia.io',
            'password' => 'secret-pass',
        ]);
        SuperAdmin::create([
            'name' => 'Super Admin',
            'email' => $admin->email,
            'password' => bcrypt('secret-pass'),
            'status' => 'active',
        ]);

        // Reject invalid password
        $this->postJson('/api/v1/workers/token', [
            'email' => 'admin@alamia.io',
            'password' => 'wrong-pass',
            'tenant_id' => 'kamal-express',
        ])
            ->assertStatus(401)
            ->assertJsonPath('error_code', 'INVALID_CREDENTIALS');

        // Super admin mints token cleanly and token authenticates against license/status
        $issued = $this->postJson('/api/v1/workers/token', [
            'email' => 'admin@alamia.io',
            'password' => 'secret-pass',
            'tenant_id' => 'kamal-express',
            'worker_name' => 'Internal QA Console',
            'device_label' => 'win-dev',
        ])
            ->assertStatus(201)
            ->assertJsonPath('ok', true)
            ->assertJsonPath('tenant_id', 'kamal-express')
            ->json();

        $this->withToken($issued['token'])
            ->getJson('/api/v1/license/status')
            ->assertStatus(200)
            ->assertJsonPath('worker_name', 'Internal QA Console');

        // Regular user cannot mint for a tenant without active membership
        $outsider = User::factory()->create([
            'email' => 'outsider@example.test',
            'password' => 'outsider-pass',
        ]);
        $this->postJson('/api/v1/workers/token', [
            'email' => 'outsider@example.test',
            'password' => 'outsider-pass',
            'tenant_id' => 'kamal-express',
        ])
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'FORBIDDEN_TENANT');

        // Attaching user to tenant allows them to mint cleanly even without passing tenant_id
        $outsider->attachToTenant($this->tenant, 'operator', false);
        $memberIssued = $this->postJson('/api/v1/workers/token', [
            'email' => 'outsider@example.test',
            'password' => 'outsider-pass',
            'worker_name' => 'Zeeshan Branch Console',
        ])
            ->assertStatus(201)
            ->assertJsonPath('tenant_id', 'kamal-express')
            ->json();

        $this->withToken($memberIssued['token'])
            ->getJson('/api/v1/license/status')
            ->assertStatus(200)
            ->assertJsonPath('tenant_id', 'kamal-express');
    }
}
