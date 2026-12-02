<?php

declare(strict_types=1);

namespace Modules\PortalControl\Actions;

use Alamia\Core\Tenant\Models\Tenant;
use App\Models\TenantMembership;
use App\Models\User;
use App\PortalControl\Models\WorkerClient;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;
use Modules\PortalControl\DTOs\TenantStaffInput;

class UpsertTenantStaffAction
{
    /**
     * Create or update a workspace staff account with team-scoped RBAC and membership status.
     */
    public function execute(Tenant $tenant, TenantStaffInput $input): TenantMembership
    {
        return DB::transaction(function () use ($tenant, $input): TenantMembership {
            $email = strtolower(trim($input->email));
            $existingUser = User::where('email', $email)->first();

            if (! $existingUser) {
                $rawPassword = trim((string) $input->password) ?: Str::random(24);
                $user = User::create([
                    'name' => trim($input->name),
                    'email' => $email,
                    'password' => Hash::make($rawPassword),
                    'email_verified_at' => now(),
                    'external_id' => 'USR_'.strtoupper(Str::random(10)),
                ]);
            } else {
                $updates = ['name' => trim($input->name)];
                if (trim((string) $input->password) !== '') {
                    $updates['password'] = Hash::make((string) $input->password);
                }
                $existingUser->update($updates);
                $user = $existingUser;
            }

            $invitedBy = $input->invitedByUserId ? User::find($input->invitedByUserId) : null;
            $membership = $tenant->addMember(
                user: $user,
                role: $input->role,
                isOwner: $input->isOwner,
                invitedBy: $invitedBy,
            );

            $status = in_array($input->status, ['active', 'suspended'], true) ? $input->status : 'active';
            if ($membership->status !== $status) {
                $membership->update(['status' => $status]);
            }

            if ($status === 'suspended') {
                WorkerClient::query()
                    ->where('tenant_id', $tenant->id)
                    ->where('user_id', $user->id)
                    ->where('status', 'active')
                    ->update(['status' => 'revoked']);
            }

            return $membership->fresh(['user']);
        });
    }
}
