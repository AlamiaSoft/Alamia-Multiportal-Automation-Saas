<?php

declare(strict_types=1);

namespace Modules\PortalControl\DTOs;

final readonly class TenantStaffInput
{
    public function __construct(
        public string $tenantId,
        public string $name,
        public string $email,
        public ?string $password = null,
        public string $role = 'operator',
        public string $status = 'active',
        public bool $isOwner = false,
        public ?int $invitedByUserId = null,
    ) {}
}
