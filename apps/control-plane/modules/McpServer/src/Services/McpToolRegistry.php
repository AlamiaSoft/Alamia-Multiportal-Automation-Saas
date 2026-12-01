<?php

namespace Modules\McpServer\Services;

class McpToolRegistry
{
    public function __construct(
        private readonly MarketingMcpToolSet $marketingTools,
        private readonly PortalControlMcpToolSet $portalTools,
    ) {}

    public function definitions(): array
    {
        return array_merge(
            $this->marketingTools->definitions(),
            $this->portalTools->definitions(),
        );
    }

    public function call(string $name, array $args): array
    {
        if ($this->marketingTools->handles($name)) {
            return $this->marketingTools->call($name, $args);
        }

        if ($this->portalTools->handles($name)) {
            return $this->portalTools->call($name, $args);
        }

        return ['ok' => false, 'error' => "Unknown MCP tool '{$name}'."];
    }
}
