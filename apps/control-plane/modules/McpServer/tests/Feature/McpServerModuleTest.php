<?php

namespace Modules\McpServer\Tests\Feature;

use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class McpServerModuleTest extends TestCase
{
    use RefreshDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        config(['mcpserver.admin_token' => 'test-mcp-secret']);
    }

    public function test_mcp_rejects_missing_or_invalid_token(): void
    {
        $this->postJson('/api/v1/mcp', ['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/list'])
            ->assertStatus(401);

        $this->withToken('wrong-secret')
            ->postJson('/api/v1/mcp', ['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/list'])
            ->assertStatus(401);
    }

    public function test_mcp_lists_marketing_and_portal_control_tools(): void
    {
        $res = $this->withToken('test-mcp-secret')
            ->postJson('/api/v1/mcp', ['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/list'])
            ->assertStatus(200)
            ->json();

        $names = array_column($res['result']['tools'], 'name');
        $this->assertContains('marketing_update_hero', $names);
        $this->assertContains('marketing_replace_plans', $names);
        $this->assertContains('portal_set_quota', $names);
        $this->assertContains('portal_list_leases', $names);
        $this->assertContains('portal_get_otp_status', $names);
    }

    public function test_mcp_updates_marketing_cms_and_portal_quotas(): void
    {
        // Update hero via MCP
        $this->withToken('test-mcp-secret')
            ->postJson('/api/v1/mcp', [
                'jsonrpc' => '2.0',
                'id' => 2,
                'method' => 'tools/call',
                'params' => [
                    'name' => 'marketing_update_hero',
                    'arguments' => [
                        'headline' => 'Automate Multi-Portal Appointments Safely',
                        'sub_headline' => 'Verified playbooks, smart slot monitoring, and quota-governed booking.',
                    ],
                ],
            ])
            ->assertStatus(200)
            ->assertJsonPath('result.isError', false)
            ->assertJsonPath('result.data.hero.headline', 'Automate Multi-Portal Appointments Safely');

        // Set tenant quota via MCP
        $this->withToken('test-mcp-secret')
            ->postJson('/api/v1/mcp', [
                'jsonrpc' => '2.0',
                'id' => 3,
                'method' => 'tools/call',
                'params' => [
                    'name' => 'portal_set_quota',
                    'arguments' => [
                        'tenant_id' => 'kamal-express',
                        'route_code' => 'vfs-pk-jp',
                        'quota_total' => 15,
                        'enabled' => true,
                    ],
                ],
            ])
            ->assertStatus(200)
            ->assertJsonPath('result.isError', false)
            ->assertJsonPath('result.data.quota.quota_total', 15)
            ->assertJsonPath('result.data.quota.remaining', 15);
    }
}
