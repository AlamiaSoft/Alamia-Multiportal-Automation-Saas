<?php

namespace Modules\McpServer\Services;

use Alamia\Core\Tenant\Models\Tenant;
use App\PortalControl\Models\BookingLease;
use App\PortalControl\Models\CountryPlaybook;
use App\PortalControl\Models\RouteQuota;
use App\PortalControl\Models\WorkerClient;
use App\PortalControl\Services\PlaybookSyncService;
use Modules\OtpGateway\Models\OtpMessage;

class PortalControlMcpToolSet
{
    public function __construct(private readonly PlaybookSyncService $playbookSync) {}

    public function definitions(): array
    {
        return [
            [
                'name' => 'portal_list_quotas',
                'description' => 'List all tenant country quotas (total, used, reserved, remaining, enabled).',
                'inputSchema' => ['type' => 'object', 'properties' => ['tenant_id' => ['type' => 'string']]],
            ],
            [
                'name' => 'portal_set_quota',
                'description' => 'Set or update booking quota for a tenant and country route (e.g. kamal-express + vfs-pk-jp).',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['tenant_id', 'route_code', 'quota_total'],
                    'properties' => [
                        'tenant_id' => ['type' => 'string'],
                        'route_code' => ['type' => 'string'],
                        'quota_total' => ['type' => 'integer'],
                        'enabled' => ['type' => 'boolean'],
                        'notes' => ['type' => 'string'],
                    ],
                ],
            ],
            [
                'name' => 'portal_list_leases',
                'description' => 'Inspect recent booking leases including AWAITING_PAYMENT RequestRefNo refs and BOOKED settlements.',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'tenant_id' => ['type' => 'string'],
                        'route_code' => ['type' => 'string'],
                        'status' => ['type' => 'string'],
                        'limit' => ['type' => 'integer'],
                    ],
                ],
            ],
            [
                'name' => 'portal_issue_worker_token',
                'description' => 'Issue a new Operator Console bearer token for a tenant (shown once).',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['tenant_id', 'name'],
                    'properties' => [
                        'tenant_id' => ['type' => 'string'],
                        'name' => ['type' => 'string'],
                        'device_label' => ['type' => 'string'],
                    ],
                ],
            ],
            [
                'name' => 'portal_revoke_worker_token',
                'description' => 'Revoke an Operator Console worker credential by worker_id.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['worker_id'],
                    'properties' => ['worker_id' => ['type' => 'integer']],
                ],
            ],
            [
                'name' => 'portal_sync_playbooks',
                'description' => 'Sync country playbooks & catalogs from domains/visa-appointments/ into the live Control Plane.',
                'inputSchema' => ['type' => 'object', 'properties' => (object) []],
            ],
            [
                'name' => 'portal_get_playbook',
                'description' => 'Inspect a country playbook summary, bookable paths, and rollout status.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['route_code'],
                    'properties' => ['route_code' => ['type' => 'string']],
                ],
            ],
            [
                'name' => 'portal_get_otp_status',
                'description' => 'Inspect masked OTP webhook delivery log & status (never returns raw OTP codes).',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'tenant_id' => ['type' => 'string'],
                        'limit' => ['type' => 'integer'],
                    ],
                ],
            ],
        ];
    }

    public function handles(string $name): bool
    {
        return str_starts_with($name, 'portal_');
    }

    public function call(string $name, array $args): array
    {
        return match ($name) {
            'portal_list_quotas' => $this->listQuotas($args),
            'portal_set_quota' => $this->setQuota($args),
            'portal_list_leases' => $this->listLeases($args),
            'portal_issue_worker_token' => $this->issueWorkerToken($args),
            'portal_revoke_worker_token' => $this->revokeWorkerToken($args),
            'portal_sync_playbooks' => $this->syncPlaybooks(),
            'portal_get_playbook' => $this->getPlaybook($args),
            'portal_get_otp_status' => $this->getOtpStatus($args),
            default => ['ok' => false, 'error' => "Unknown portal MCP tool '{$name}'."],
        };
    }

    private function listQuotas(array $args): array
    {
        $q = RouteQuota::query()->orderBy('tenant_id')->orderBy('route_code');
        if (! empty($args['tenant_id'])) {
            $q->where('tenant_id', (string) $args['tenant_id']);
        }

        return [
            'ok' => true,
            'quotas' => $q->get()->map(fn (RouteQuota $r): array => [
                'tenant_id' => $r->tenant_id,
                'route_code' => $r->route_code,
                'enabled' => (bool) $r->enabled,
                'quota_total' => $r->quota_total,
                'quota_used' => $r->quota_used,
                'quota_reserved' => $r->quota_reserved,
                'remaining' => $r->remaining(),
                'expires_at' => $r->expires_at?->toIso8601String(),
            ])->all(),
        ];
    }

    private function setQuota(array $args): array
    {
        $tenantId = trim((string) ($args['tenant_id'] ?? ''));
        $routeCode = trim((string) ($args['route_code'] ?? ''));
        if ($tenantId === '' || $routeCode === '') {
            return ['ok' => false, 'error' => 'tenant_id and route_code are required.'];
        }

        Tenant::withoutEvents(function () use ($tenantId): void {
            Tenant::firstOrCreate(
                ['id' => $tenantId],
                ['name' => ucwords(str_replace('-', ' ', $tenantId)), 'status' => 'active', 'plan' => 'pilot']
            );
        });

        $quota = RouteQuota::updateOrCreate(
            ['tenant_id' => $tenantId, 'route_code' => $routeCode],
            [
                'quota_total' => max(0, (int) ($args['quota_total'] ?? 0)),
                'enabled' => array_key_exists('enabled', $args) ? (bool) $args['enabled'] : true,
                'notes' => array_key_exists('notes', $args) ? (string) $args['notes'] : null,
            ]
        );

        return [
            'ok' => true,
            'quota' => [
                'tenant_id' => $quota->tenant_id,
                'route_code' => $quota->route_code,
                'enabled' => (bool) $quota->enabled,
                'quota_total' => $quota->quota_total,
                'quota_used' => $quota->quota_used,
                'quota_reserved' => $quota->quota_reserved,
                'remaining' => $quota->remaining(),
            ],
        ];
    }

    private function listLeases(array $args): array
    {
        $q = BookingLease::query()->orderByDesc('created_at');
        if (! empty($args['tenant_id'])) {
            $q->where('tenant_id', (string) $args['tenant_id']);
        }
        if (! empty($args['route_code'])) {
            $q->where('route_code', (string) $args['route_code']);
        }
        if (! empty($args['status'])) {
            $q->where('status', strtoupper((string) $args['status']));
        }
        $limit = min(100, max(1, (int) ($args['limit'] ?? 25)));

        return [
            'ok' => true,
            'leases' => $q->limit($limit)->get()->map(fn (BookingLease $l): array => [
                'lease_id' => $l->id,
                'tenant_id' => $l->tenant_id,
                'route_code' => $l->route_code,
                'center_code' => $l->center_code,
                'category_code' => $l->category_code,
                'status' => $l->status,
                'portal_ref_no' => $l->portal_ref_no,
                'created_at' => $l->created_at?->toIso8601String(),
                'completed_at' => $l->completed_at?->toIso8601String(),
            ])->all(),
        ];
    }

    private function issueWorkerToken(array $args): array
    {
        $tenantId = trim((string) ($args['tenant_id'] ?? ''));
        $name = trim((string) ($args['name'] ?? ''));
        if ($tenantId === '' || $name === '') {
            return ['ok' => false, 'error' => 'tenant_id and name are required.'];
        }

        [$worker, $plaintext] = WorkerClient::issue(
            tenantId: $tenantId,
            name: $name,
            deviceLabel: (string) ($args['device_label'] ?? ''),
        );

        return [
            'ok' => true,
            'worker_id' => $worker->id,
            'token_prefix' => $worker->token_prefix,
            'plaintext_token_once' => $plaintext,
        ];
    }

    private function revokeWorkerToken(array $args): array
    {
        $worker = WorkerClient::find((int) ($args['worker_id'] ?? 0));
        if (! $worker) {
            return ['ok' => false, 'error' => 'Worker client not found.'];
        }
        $worker->update(['status' => 'revoked']);

        return ['ok' => true, 'worker_id' => $worker->id, 'status' => 'revoked'];
    }

    private function syncPlaybooks(): array
    {
        $synced = $this->playbookSync->syncFromDomains();

        return ['ok' => true, 'synced' => $synced];
    }

    private function getPlaybook(array $args): array
    {
        $pb = CountryPlaybook::where('route_code', (string) ($args['route_code'] ?? ''))->first();
        if (! $pb) {
            return ['ok' => false, 'error' => 'Playbook not found.'];
        }

        return [
            'ok' => true,
            'route_code' => $pb->route_code,
            'title' => $pb->title,
            'rollout_status' => $pb->rollout_status,
            'bookable_paths' => $pb->bookablePaths(),
            'total_paths' => $pb->totalPathsCount(),
            'web_url' => url("/playbooks/{$pb->route_code}"),
        ];
    }

    private function getOtpStatus(array $args): array
    {
        $q = OtpMessage::query()->orderByDesc('received_at');
        if (! empty($args['tenant_id'])) {
            $q->where('tenant_id', (string) $args['tenant_id']);
        }
        $limit = min(50, max(1, (int) ($args['limit'] ?? 20)));

        // Security invariant: NEVER expose plaintext or encrypted OTP values via MCP
        return [
            'ok' => true,
            'messages' => $q->limit($limit)->get()->map(fn (OtpMessage $m): array => [
                'id' => $m->id,
                'tenant_id' => $m->tenant_id,
                'channel' => $m->channel,
                'recipient_masked' => preg_replace('/(^..).*(@.*$)/', '$1***$2', $m->recipient),
                'detected_route_code' => $m->detected_route_code,
                'status' => $m->maskedStatus(),
                'received_at' => $m->received_at?->toIso8601String(),
                'expires_at' => $m->expires_at?->toIso8601String(),
            ])->all(),
        ];
    }
}
