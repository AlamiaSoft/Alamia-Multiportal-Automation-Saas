<?php

namespace App\PortalControl\Models;

use Illuminate\Database\Eloquent\Model;

class CountryPlaybook extends Model
{
    protected $table = 'portal_country_playbooks';

    protected $fillable = [
        'route_code',
        'domain_id',
        'provider_code',
        'title',
        'origin_region',
        'destination_region',
        'base_url',
        'route_header',
        'rollout_status',
        'workflow_version',
        'catalog_json',
        'appointment_paths_json',
        'verification_policy_json',
        'workflow_steps_json',
        'operator_guide_md',
        'sample_csv',
        'synced_at',
    ];

    protected $casts = [
        'catalog_json' => 'array',
        'appointment_paths_json' => 'array',
        'verification_policy_json' => 'array',
        'workflow_steps_json' => 'array',
        'synced_at' => 'datetime',
    ];

    public function bookablePaths(): array
    {
        return array_values(array_filter(
            $this->appointment_paths_json ?? [],
            fn (array $p): bool => (bool) ($p['bookable'] ?? false)
        ));
    }

    public function totalPathsCount(): int
    {
        return count($this->appointment_paths_json ?? []);
    }
}
