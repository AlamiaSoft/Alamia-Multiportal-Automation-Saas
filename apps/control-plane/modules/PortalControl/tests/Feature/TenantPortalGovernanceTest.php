<?php

declare(strict_types=1);

namespace Modules\PortalControl\Tests\Feature;

use Alamia\Core\Authorization\Models\SuperAdmin;
use Alamia\Core\Tenant\Models\Tenant;
use App\Models\TenantMembership;
use App\Models\User;
use App\PortalControl\Models\BookingLease;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Modules\OtpGateway\Models\OtpMessage;
use Modules\PortalControl\Actions\RemoveTenantStaffAction;
use Modules\PortalControl\Actions\RestoreTenantLicenseAction;
use Modules\PortalControl\Actions\RevokeAllWorkerSessionsAction;
use Modules\PortalControl\Actions\RevokeTenantLicenseAction;
use Modules\PortalControl\Actions\ToggleStaffMembershipStatusAction;
use Modules\PortalControl\Actions\ToggleWorkerSessionStatusAction;
use Modules\PortalControl\Actions\UpsertTenantStaffAction;
use Modules\PortalControl\DTOs\TenantStaffInput;
use Modules\PortalControl\Queries\TenantPortalMetricsQuery;
use Tests\TestCase;

class TenantPortalGovernanceTest extends TestCase
{
    use RefreshDatabase;

    private Tenant $tenant;

    private Tenant $otherTenant;

    protected function setUp(): void
    {
        parent::setUp();

        $this->tenant = Tenant::withoutEvents(fn () => Tenant::create([
            'id' => 'kamal-express',
            'name' => 'KamalExpress',
            'email' => 'ops@kamalexpress.test',
            'status' => 'active',
            'plan' => 'pilot',
            'max_seats' => 5,
        ]));

        $this->otherTenant = Tenant::withoutEvents(fn () => Tenant::create([
            'id' => 'other-agency',
            'name' => 'Other Agency',
            'email' => 'ops@other.test',
            'status' => 'active',
            'plan' => 'pilot',
            'max_seats' => 5,
        ]));

        RouteQuota::create([
            'tenant_id' => $this->tenant->id,
            'route_code' => 'vfs-pk-jp',
            'enabled' => true,
            'quota_total' => 10,
            'quota_used' => 2,
            'quota_reserved' => 1,
        ]);
    }

    public function test_tenant_admin_can_access_app_panel_pages_and_cross_tenant_is_blocked(): void
    {
        $ownerMembership = app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Zeeshan Owner',
                email: 'zeeshan@kamalexpress.test',
                password: 'password123',
                role: 'admin',
                isOwner: true,
            )
        );
        $owner = $ownerMembership->user;

        $outsiderMembership = app(UpsertTenantStaffAction::class)->execute(
            $this->otherTenant,
            new TenantStaffInput(
                tenantId: $this->otherTenant->id,
                name: 'Other Owner',
                email: 'owner@other.test',
                password: 'password123',
                role: 'admin',
                isOwner: true,
            )
        );
        $outsider = $outsiderMembership->user;

        WorkerClient::issue($this->tenant->id, 'KamalVisibleConsole', 'win-1', null, $owner->id);
        WorkerClient::issue($this->otherTenant->id, 'OtherSecretConsole', 'win-9', null, $outsider->id);

        $this->actingAs($owner)->get('/app/kamal-express')->assertSuccessful();
        $this->actingAs($owner)->get('/app/kamal-express/staff')->assertSuccessful()->assertSee('Zeeshan Owner')->assertDontSee('Other Owner');
        $this->actingAs($owner)->get('/app/kamal-express/quotas')->assertSuccessful();
        $this->actingAs($owner)->get('/app/kamal-express/booking-leases')->assertSuccessful();
        $this->actingAs($owner)
            ->get('/app/kamal-express/worker-sessions')
            ->assertSuccessful()
            ->assertSee('KamalVisibleConsole')
            ->assertDontSee('OtherSecretConsole');

        // Cross-tenant isolation: outsider cannot access KamalExpress tenant or pages
        $this->assertFalse($outsider->canAccessTenant($this->tenant));
        $this->actingAs($outsider)->get('/app/kamal-express/staff')->assertRedirect();

        // Operator staff can view dashboard but cannot govern staff or Force Logout sessions
        $staffMembership = app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Bilal Operator',
                email: 'bilal.rb@kamalexpress.test',
                password: 'password123',
                role: 'operator',
                isOwner: false,
            )
        );
        $staff = $staffMembership->user;
        $this->assertTrue($owner->isTenantAdmin($this->tenant));
        $this->assertFalse($staff->isTenantAdmin($this->tenant));
        $this->actingAs($staff)->get('/app/kamal-express')->assertSuccessful();
        $this->actingAs($staff)->get('/app/kamal-express/staff')->assertForbidden();
        $this->actingAs($staff)->get('/app/kamal-express/worker-sessions')->assertForbidden();
    }

    public function test_web_login_redirects_tenant_owner_to_tenant_dashboard(): void
    {
        app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Zeeshan Owner',
                email: 'zeeshan@kamalexpress.local',
                password: 'password',
                role: 'admin',
                isOwner: true,
            )
        );

        $this->post('/login', [
            'email' => 'zeeshan@kamalexpress.local',
            'password' => 'password',
        ])->assertRedirect('/app/kamal-express');
    }

    public function test_staff_lifecycle_worker_attribution_and_suspension_enforced_fail_closed(): void
    {
        $staffMembership = app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Bilal Operator',
                email: 'bilal@kamalexpress.test',
                password: 'staff-pass-99',
                role: 'operator',
            )
        );
        $staffUser = $staffMembership->user;
        $this->assertTrue(Hash::check('staff-pass-99', (string) $staffUser->password));
        $this->assertEquals('operator', $staffMembership->getRole());

        // Staff exchanges central credentials for Operator Console bearer token
        $issued = $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal@kamalexpress.test',
            'password' => 'staff-pass-99',
            'device_label' => 'desk-pc-1',
        ])
            ->assertStatus(201)
            ->assertJsonPath('user_id', $staffUser->id)
            ->assertJsonPath('user_name', 'Bilal Operator')
            ->assertJsonPath('tenant_id', 'kamal-express')
            ->json();

        $token = $issued['token'];
        $worker = WorkerClient::findOrFail($issued['worker_id']);
        $this->assertEquals($staffUser->id, $worker->user_id);

        // Authenticated license/status includes staff identity
        $this->withToken($token)
            ->getJson('/api/v1/license/status')
            ->assertStatus(200)
            ->assertJsonPath('user_name', 'Bilal Operator')
            ->assertJsonPath('user_email', 'bilal@kamalexpress.test');

        // Metrics query aggregates staff, quotas, leases, and worker sessions
        BookingLease::create([
            'tenant_id' => $this->tenant->id,
            'worker_client_id' => $worker->id,
            'route_code' => 'vfs-pk-jp',
            'center_code' => 'JPIA',
            'status' => BookingLease::STATUS_AWAITING_PAYMENT,
            'portal_ref_no' => '1051331199',
        ]);
        $metrics = app(TenantPortalMetricsQuery::class)->fetch($this->tenant);
        $this->assertEquals(1, $metrics->activeStaffCount);
        $this->assertEquals(7, $metrics->remainingQuota);
        $this->assertEquals(1, $metrics->awaitingPaymentCount);
        $this->assertEquals(1, $metrics->activeWorkerSessionsCount);

        // Re-logging in on the same device supersedes the prior active token cleanly
        $reissued = $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal@kamalexpress.test',
            'password' => 'staff-pass-99',
            'device_label' => 'desk-pc-1',
        ])->assertStatus(201)->json();
        $this->assertEquals('revoked', $worker->fresh()->status);

        // Logout endpoint revokes the current token immediately
        $this->withToken($reissued['token'])
            ->postJson('/api/v1/workers/revoke-current')
            ->assertStatus(200)
            ->assertJsonPath('status', 'revoked');

        // Re-issue active token to test staff suspension enforcement
        $issued2 = $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal@kamalexpress.test',
            'password' => 'staff-pass-99',
            'device_label' => 'desk-pc-1',
        ])->assertStatus(201)->json();
        $token = $issued2['token'];
        $worker = WorkerClient::findOrFail($issued2['worker_id']);

        // Even if worker status were active while membership is suspended, middleware blocks with STAFF_SUSPENDED
        $staffMembership->update(['status' => 'suspended']);
        $this->withToken($token)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'STAFF_SUSPENDED');

        // Re-activate membership, then suspend via ToggleStaffMembershipStatusAction -> disables login & revokes WorkerClient
        $staffMembership->update(['status' => 'active']);
        app(ToggleStaffMembershipStatusAction::class)->execute($staffMembership);
        $this->assertEquals('revoked', $worker->fresh()->status);
        $this->assertEquals(WorkerClient::REASON_STAFF_DISABLED, $worker->fresh()->revoked_reason);

        $this->withToken($token)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'STAFF_SUSPENDED');

        // Disabling staff login blocks both Operator Console token issue AND /login web sign-in
        $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal@kamalexpress.test',
            'password' => 'staff-pass-99',
        ])->assertStatus(403)->assertJsonPath('error_code', 'STAFF_SUSPENDED');

        $this->post('/login', [
            'email' => 'bilal@kamalexpress.test',
            'password' => 'staff-pass-99',
        ])->assertSessionHasErrors('email');
        $this->assertGuest();

        // Removing staff member detaches membership cleanly
        app(RemoveTenantStaffAction::class)->execute($this->tenant, $staffMembership->fresh());
        $this->assertNull(TenantMembership::find($staffMembership->id));

        // Force Logout All Consoles revokes only active sessions within the target tenant
        $w1 = WorkerClient::issue($this->tenant->id, 'Desk 1', 'win-a')[0];
        $w2 = WorkerClient::issue($this->tenant->id, 'Desk 2', 'win-b')[0];
        $otherWorker = WorkerClient::issue($this->otherTenant->id, 'Other PC')[0];

        $revokedCount = app(RevokeAllWorkerSessionsAction::class)->execute($this->tenant->id);
        $this->assertSame(2, $revokedCount);
        $this->assertSame('revoked', $w1->fresh()->status);
        $this->assertSame(WorkerClient::REASON_FORCE_LOGOUT, $w1->fresh()->revoked_reason);
        $this->assertSame('revoked', $w2->fresh()->status);
        $this->assertSame('active', $otherWorker->fresh()->status);

        // Cross-tenant worker toggle denied
        $this->expectException(\Symfony\Component\HttpKernel\Exception\HttpException::class);
        app(ToggleWorkerSessionStatusAction::class)->execute($this->tenant->id, $otherWorker);
    }

    public function test_force_logout_vs_license_revoke_vs_license_expiry_separation(): void
    {
        $membership = app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Bilal Operator',
                email: 'bilal.sep@kamalexpress.test',
                password: 'staff-pass-99',
                role: 'operator',
                isOwner: false,
            )
        );

        // 1. Staff signs in -> active session
        $login = $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal.sep@kamalexpress.test',
            'password' => 'staff-pass-99',
            'device_label' => 'desk-sep-1',
        ])->assertStatus(201)->json();
        $token = $login['token'];
        $worker = WorkerClient::findOrFail($login['worker_id']);

        // 2. Force Logout terminates only this session -> staff CAN sign back in
        app(ToggleWorkerSessionStatusAction::class)->execute($this->tenant->id, $worker);
        $this->assertSame(WorkerClient::REASON_FORCE_LOGOUT, $worker->fresh()->revoked_reason);
        $this->withToken($token)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'SESSION_FORCE_LOGGED_OUT');

        // Re-enabling a forced-out interactive session directly is ignored (must sign in fresh)
        app(ToggleWorkerSessionStatusAction::class)->execute($this->tenant->id, $worker->fresh());
        $this->assertSame('revoked', $worker->fresh()->status);

        // Staff logs back in cleanly
        $relogin = $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal.sep@kamalexpress.test',
            'password' => 'staff-pass-99',
            'device_label' => 'desk-sep-1',
        ])->assertStatus(201)->json();
        $activeToken = $relogin['token'];

        // 3. Root Admin revokes Agency License (non-payment) -> blocks live workers AND new logins with LICENSE_REVOKED
        app(RevokeTenantLicenseAction::class)->execute($this->tenant, 'suspended', 'Invoice #INV-402 overdue');
        $this->withToken($activeToken)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'LICENSE_REVOKED');
        $this->withToken($activeToken)
            ->postJson('/api/v1/bookings/authorize', ['route_code' => 'vfs-pk-jp'])
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'LICENSE_REVOKED');
        $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal.sep@kamalexpress.test',
            'password' => 'staff-pass-99',
        ])->assertStatus(403)->assertJsonPath('error_code', 'LICENSE_REVOKED');

        // 4. Root Admin restores license -> staff can sign in and resume work immediately
        app(RestoreTenantLicenseAction::class)->execute($this->tenant->fresh());
        $this->withToken($activeToken)->getJson('/api/v1/license/status')->assertStatus(200);

        // 5. Expired subscription -> blocks automatically with LICENSE_EXPIRED
        $this->tenant->fresh()->update(['subscription_ends_at' => now()->subDay()]);
        $this->withToken($activeToken)
            ->getJson('/api/v1/license/status')
            ->assertStatus(403)
            ->assertJsonPath('error_code', 'LICENSE_EXPIRED');
        $this->postJson('/api/v1/workers/token', [
            'email' => 'bilal.sep@kamalexpress.test',
            'password' => 'staff-pass-99',
        ])->assertStatus(403)->assertJsonPath('error_code', 'LICENSE_EXPIRED');
    }

    public function test_super_admin_tenants_and_worker_clients_pages_render_even_without_external_id(): void
    {
        $admin = User::factory()->create([
            'name' => 'Root Super Admin',
            'email' => 'root@alamia.io',
        ]);
        SuperAdmin::create([
            'name' => 'Root Super Admin',
            'email' => 'root@alamia.io',
            'password' => Hash::make('password'),
            'status' => 'active',
        ]);

        // Force external_id null to match DB rows inserted prior to HasExternalId observers
        \Illuminate\Support\Facades\DB::table('tenants')
            ->where('id', $this->tenant->id)
            ->update(['external_id' => null]);

        WorkerClient::issue($this->tenant->id, 'Console Live', 'pc-1', null, $admin->id);

        $this->actingAs($admin)->get('/admin/tenants')->assertSuccessful()->assertSee('KamalExpress');
        $this->actingAs($admin)->get('/admin/tenants/kamal-express')->assertSuccessful();
        $this->actingAs($admin)->get('/admin/tenants/kamal-express/edit')->assertSuccessful();
        $this->actingAs($admin)->get('/admin/portal-control/worker-clients')->assertSuccessful()->assertSee('Console Live');

        // Verify email_verified_at is fillable & persisted when updated via User model / Admin EditUser
        $unverified = User::factory()->unverified()->create(['email' => 'check@kamalexpress.test']);
        $verifiedAt = now();
        $unverified->update(['email_verified_at' => $verifiedAt]);
        $this->assertNotNull($unverified->fresh()->email_verified_at);
    }

    public function test_cloudflare_tunnel_forwarded_https_headers_and_healthcheck_are_trusted(): void
    {
        $this->get('/up')->assertStatus(200);

        $response = $this->withHeaders([
            'X-Forwarded-Proto' => 'https',
            'X-Forwarded-Host' => 'control.alamia.test',
            'X-Forwarded-Port' => '443',
        ])->get('/app');

        $response->assertRedirect();
        $location = (string) $response->headers->get('Location');
        $this->assertStringStartsWith('https://control.alamia.test/', $location);
    }

    public function test_super_admin_can_view_masked_email_and_mobile_otps_and_non_admin_is_blocked(): void
    {
        $admin = User::factory()->create([
            'name' => 'Root Super Admin',
            'email' => 'otp-root@alamia.io',
        ]);
        SuperAdmin::create([
            'name' => 'Root Super Admin',
            'email' => 'otp-root@alamia.io',
            'password' => Hash::make('password'),
            'status' => 'active',
        ]);

        $ownerMembership = app(UpsertTenantStaffAction::class)->execute(
            $this->tenant,
            new TenantStaffInput(
                tenantId: $this->tenant->id,
                name: 'Zeeshan Owner',
                email: 'zeeshan.otp@kamalexpress.test',
                password: 'password123',
                role: 'admin',
                isOwner: true,
            )
        );
        $owner = $ownerMembership->user;

        $emailOtp = OtpMessage::create([
            'tenant_id' => $this->tenant->id,
            'channel' => 'email',
            'recipient' => 'kamalexpress094@gmail.com',
            'sender' => 'donotreply@vfshelpline.com',
            'subject' => 'One Time Password',
            'detected_route_code' => 'vfs-pk-jp',
            'detected_portal_url' => 'https://visa.vfsglobal.com/pak/en/jpn/',
            'otp_code_encrypted' => '433056',
            'received_at' => now(),
            'expires_at' => now()->addMinutes(3),
        ]);

        $smsOtp = OtpMessage::create([
            'tenant_id' => $this->tenant->id,
            'channel' => 'sms',
            'recipient' => '+923001234567',
            'sender' => 'VFS-SMS',
            'subject' => '',
            'detected_route_code' => 'vfs-pk-at',
            'otp_code_encrypted' => '889921',
            'received_at' => now()->subMinute(),
            'expires_at' => now()->addMinutes(2),
            'consumed_at' => now(),
        ]);

        $this->assertSame('••••56', $emailOtp->maskedOtp());
        $this->assertSame('433056', $emailOtp->safePlaintextOtp());
        $this->assertSame('••••21', $smsOtp->maskedOtp());
        $this->assertSame('AVAILABLE', $emailOtp->maskedStatus());
        $this->assertSame('CONSUMED', $smsOtp->maskedStatus());

        // Root Admin sees both Email & Mobile OTP rows, masked in table without plaintext exposure
        $this->actingAs($admin)
            ->get('/admin/portal-control/otp-messages')
            ->assertSuccessful()
            ->assertSee('kamalexpress094@gmail.com')
            ->assertSee('+923001234567')
            ->assertSee('Email')
            ->assertSee('Mobile (SMS)')
            ->assertSee('••••56')
            ->assertSee('••••21')
            ->assertDontSee('433056')
            ->assertDontSee('889921');

        // Tenant owner / staff are blocked from Root Admin OTP viewer
        $blockedRes = $this->actingAs($owner)->get('/admin/portal-control/otp-messages');
        $this->assertContains($blockedRes->status(), [403, 404]);
    }

    public function test_tenant_payment_cards_registry_and_authorization(): void
    {
        $tenant = Tenant::create(['id' => 'cards-agency', 'name' => 'Cards Agency']);
        $owner = User::factory()->create(['email' => 'cards-owner@agency.test']);
        $owner->attachToTenant($tenant, 'admin', true);

        $operator = User::factory()->create(['email' => 'cards-op@agency.test']);
        $operator->attachToTenant($tenant, 'operator', false);

        \Modules\OtpGateway\Models\PaymentCard::create([
            'tenant_id' => $tenant->id,
            'label' => 'Primary Visa',
            'card_last4' => '7390',
            'registered_phone' => '+92 300 1111111',
            'bank_name' => 'Global Card Issuer',
        ]);

        // Tenant admin sees Payment Cards & Phones page and phone-specific webhook URL
        $this->actingAs($owner)
            ->get("/app/{$tenant->id}/payment-cards")
            ->assertSuccessful()
            ->assertSee('Primary Visa')
            ->assertSee('••••7390')
            ->assertSee('+923001111111');

        // Operator cannot manage payment cards
        $opRes = $this->actingAs($operator)->get("/app/{$tenant->id}/payment-cards");
        $this->assertContains($opRes->status(), [403, 404]);
    }
}
