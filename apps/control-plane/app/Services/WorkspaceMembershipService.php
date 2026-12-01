<?php

declare(strict_types=1);

namespace App\Services;

use Alamia\Core\Tenant\Models\Tenant;
use App\Models\TenantInvitation;
use App\Models\TenantMembership;
use App\Models\User;
use DomainException;
use Illuminate\Support\Str;
use Spatie\Permission\Models\Role;

class WorkspaceMembershipService
{
    /**
     * Create an invitation to join a workspace.
     */
    public function invite(Tenant $tenant, string $email, string $role, User $invitedBy): TenantInvitation
    {
        if (! $tenant->hasAvailableSeats()) {
            throw new DomainException("Cannot invite user: workspace seat limit of {$tenant->max_seats} reached.");
        }

        // Check if user is already an active member of this workspace
        $existingUser = User::where('email', $email)->first();
        if ($existingUser) {
            $isMember = $tenant->users()
                ->where('users.id', $existingUser->id)
                ->wherePivot('status', 'active')
                ->exists();

            if ($isMember) {
                throw new DomainException("User {$email} is already an active member of this workspace.");
            }
        }

        // Check for existing pending invitation
        $existingInvitation = TenantInvitation::where('tenant_id', $tenant->id)
            ->where('email', $email)
            ->whereNull('accepted_at')
            ->where('expires_at', '>', now())
            ->first();

        if ($existingInvitation) {
            return $existingInvitation;
        }

        return TenantInvitation::create([
            'tenant_id' => $tenant->id,
            'email' => $email,
            'role' => $role,
            'token' => Str::random(40),
            'invited_by' => $invitedBy->id,
            'expires_at' => now()->addDays(7),
        ]);
    }

    /**
     * Accept a workspace invitation with a user account.
     */
    public function acceptInvitation(string $token, User $user): TenantMembership
    {
        $invitation = TenantInvitation::where('token', $token)->first();

        if (! $invitation) {
            throw new DomainException('Invalid invitation token.');
        }

        return $invitation->accept($user);
    }

    /**
     * Assign or update a user's role in a workspace.
     */
    public function assignRole(Tenant $tenant, User $user, string $roleName): void
    {
        setPermissionsTeamId($tenant->id);

        $role = Role::firstOrCreate([
            'name' => $roleName,
            'guard_name' => 'web',
            'tenant_id' => $tenant->id,
        ]);

        $user->syncRoles([$role]);
    }

    /**
     * Remove a user from a workspace.
     */
    public function removeMember(Tenant $tenant, User $user): void
    {
        $membership = TenantMembership::where('tenant_id', $tenant->id)
            ->where('user_id', $user->id)
            ->first();

        if ($membership && $membership->is_owner) {
            throw new DomainException('Cannot remove the workspace owner. Transfer ownership first.');
        }

        $tenant->removeMember($user);
    }

    /**
     * Transfer workspace ownership from current owner to another active member.
     */
    public function transferOwnership(Tenant $tenant, User $currentOwner, User $newOwner): void
    {
        $currentMembership = TenantMembership::where('tenant_id', $tenant->id)
            ->where('user_id', $currentOwner->id)
            ->firstOrFail();

        if (! $currentMembership->is_owner) {
            throw new DomainException('Only the current workspace owner can transfer ownership.');
        }

        $newMembership = TenantMembership::where('tenant_id', $tenant->id)
            ->where('user_id', $newOwner->id)
            ->where('status', 'active')
            ->firstOrFail();

        $currentMembership->update(['is_owner' => false]);
        $newMembership->update(['is_owner' => true]);

        $this->assignRole($tenant, $newOwner, 'admin');
    }
}
