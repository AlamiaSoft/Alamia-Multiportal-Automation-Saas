<?php

declare(strict_types=1);

namespace Tests\Feature;

use Alamia\Core\Tenant\Models\Tenant;
use App\Models\TenantInvitation;
use App\Models\TenantMembership;
use App\Models\User;
use App\Services\WorkspaceMembershipService;
use DomainException;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Spatie\Permission\Models\Permission;
use Spatie\Permission\Models\Role;
use Tests\TestCase;

class WorkspaceMembershipTest extends TestCase
{
    use RefreshDatabase;

    private WorkspaceMembershipService $membershipService;

    protected function setUp(): void
    {
        parent::setUp();
        $this->membershipService = new WorkspaceMembershipService;
    }

    public function test_user_can_belong_to_multiple_tenants_with_different_roles(): void
    {
        $tenantA = Tenant::firstOrCreate(['id' => 'tenant-a'], ['name' => 'Tenant A', 'status' => 'active', 'max_seats' => 5]);
        $tenantB = Tenant::firstOrCreate(['id' => 'tenant-b'], ['name' => 'Tenant B', 'status' => 'active', 'max_seats' => 5]);

        $user = User::factory()->create([
            'email' => 'multi@example.com',
        ]);

        // Attach with 'admin' in Tenant A and 'agent' in Tenant B
        $tenantA->addMember($user, 'admin', isOwner: true);
        $tenantB->addMember($user, 'agent', isOwner: false);

        // Verify Tenant A role context
        setPermissionsTeamId('tenant-a');
        $user->unsetRelation('roles')->unsetRelation('permissions');
        $this->assertTrue($user->hasRole('admin'));
        $this->assertFalse($user->hasRole('agent'));
        $this->assertEquals('admin', $user->getRoleInTenant('tenant-a'));

        // Verify Tenant B role context
        setPermissionsTeamId('tenant-b');
        $user->unsetRelation('roles')->unsetRelation('permissions');
        $this->assertTrue($user->hasRole('agent'));
        $this->assertFalse($user->hasRole('admin'));
        $this->assertEquals('agent', $user->getRoleInTenant('tenant-b'));
    }

    public function test_permissions_are_isolated_per_tenant_team(): void
    {
        $tenantA = Tenant::firstOrCreate(['id' => 'perm-tenant-a'], ['name' => 'Perm Tenant A', 'status' => 'active', 'max_seats' => 5]);
        $tenantB = Tenant::firstOrCreate(['id' => 'perm-tenant-b'], ['name' => 'Perm Tenant B', 'status' => 'active', 'max_seats' => 5]);

        $user = User::factory()->create();

        $tenantA->addMember($user, 'manager');
        $tenantB->addMember($user, 'viewer');

        // Create permission and assign to manager role in tenant A
        $permission = Permission::firstOrCreate(['name' => 'edit_bookings', 'guard_name' => 'web']);

        setPermissionsTeamId('perm-tenant-a');
        $roleA = Role::where('tenant_id', 'perm-tenant-a')->where('name', 'manager')->first();
        $roleA->givePermissionTo($permission);
        app(\Spatie\Permission\PermissionRegistrar::class)->forgetCachedPermissions();

        // Tenant A: User has permission
        setPermissionsTeamId('perm-tenant-a');
        $user->unsetRelation('roles')->unsetRelation('permissions');
        $this->assertTrue($user->hasPermissionTo('edit_bookings'));

        // Tenant B: User does NOT have permission
        setPermissionsTeamId('perm-tenant-b');
        $user->unsetRelation('roles')->unsetRelation('permissions');
        $this->assertFalse($user->hasPermissionTo('edit_bookings'));
    }

    public function test_workspace_seat_limit_is_enforced(): void
    {
        $tenant = Tenant::firstOrCreate(
            ['id' => 'seat-limited-tenant'],
            ['name' => 'Seat Limited', 'status' => 'active', 'max_seats' => 2]
        );

        $user1 = User::factory()->create();
        $user2 = User::factory()->create();
        $user3 = User::factory()->create();

        $tenant->addMember($user1, 'admin', isOwner: true);
        $tenant->addMember($user2, 'member');

        $this->assertEquals(2, $tenant->activeMembersCount());
        $this->assertFalse($tenant->hasAvailableSeats());

        $this->expectException(DomainException::class);
        $tenant->addMember($user3, 'member');
    }

    public function test_invitation_lifecycle_create_and_accept(): void
    {
        $tenant = Tenant::firstOrCreate(
            ['id' => 'invite-tenant'],
            ['name' => 'Invite Tenant', 'status' => 'active', 'max_seats' => 5]
        );

        $owner = User::factory()->create();
        $tenant->addMember($owner, 'admin', isOwner: true);

        // Create invitation
        $invitation = $this->membershipService->invite(
            $tenant,
            'invitee@example.com',
            'agent',
            $owner
        );

        $this->assertNotNull($invitation->token);
        $this->assertTrue($invitation->isValid());
        $this->assertFalse($invitation->isAccepted());

        // Create user and accept invitation
        $inviteeUser = User::factory()->create(['email' => 'invitee@example.com']);
        $membership = $this->membershipService->acceptInvitation($invitation->token, $inviteeUser);

        $this->assertInstanceOf(TenantMembership::class, $membership);
        $this->assertTrue($invitation->fresh()->isAccepted());
        $this->assertEquals('agent', $inviteeUser->getRoleInTenant($tenant));
    }

    public function test_expired_invitation_cannot_be_accepted(): void
    {
        $tenant = Tenant::firstOrCreate(
            ['id' => 'expired-invite-tenant'],
            ['name' => 'Expired Tenant', 'status' => 'active', 'max_seats' => 5]
        );

        $owner = User::factory()->create();
        $tenant->addMember($owner, 'admin', isOwner: true);

        $invitation = TenantInvitation::create([
            'tenant_id' => $tenant->id,
            'email' => 'late@example.com',
            'role' => 'member',
            'token' => 'expired-token-123',
            'invited_by' => $owner->id,
            'expires_at' => now()->subDay(),
        ]);

        $user = User::factory()->create(['email' => 'late@example.com']);

        $this->expectException(DomainException::class);
        $this->membershipService->acceptInvitation('expired-token-123', $user);
    }

    public function test_workspace_owner_cannot_be_removed_without_transferring_ownership(): void
    {
        $tenant = Tenant::firstOrCreate(
            ['id' => 'owner-protection-tenant'],
            ['name' => 'Protected Tenant', 'status' => 'active', 'max_seats' => 5]
        );

        $owner = User::factory()->create();
        $member = User::factory()->create();

        $tenant->addMember($owner, 'admin', isOwner: true);
        $tenant->addMember($member, 'agent', isOwner: false);

        $this->expectException(DomainException::class);
        $this->membershipService->removeMember($tenant, $owner);
    }

    public function test_workspace_ownership_can_be_transferred(): void
    {
        $tenant = Tenant::firstOrCreate(
            ['id' => 'transfer-owner-tenant'],
            ['name' => 'Transfer Tenant', 'status' => 'active', 'max_seats' => 5]
        );

        $owner = User::factory()->create();
        $newOwner = User::factory()->create();

        $tenant->addMember($owner, 'admin', isOwner: true);
        $tenant->addMember($newOwner, 'agent', isOwner: false);

        $this->membershipService->transferOwnership($tenant, $owner, $newOwner);

        $this->assertEquals($newOwner->id, $tenant->owner()->id);
        $this->assertEquals('admin', $newOwner->getRoleInTenant($tenant));
    }
}
