---
name: alamia-copilot-mcp
description: Architecture, tool definition schema, and integration patterns for building AI Copilot MCP tools and endpoints in the Alamia SaaS Platform Starter.
---

# Alamia Copilot & MCP Tools Skill

This skill explains how to build, test, and expose MCP-compliant (Model Context Protocol) AI Copilot endpoints and tool definitions across modules in the **Alamia SaaS Platform Starter**.

---

## 1. Copilot Architecture

Alamia provides a bi-directional AI integration layer:
1. **AI Copilot JSON-RPC Endpoint**: Standard HTTP MCP server at `/app/{tenant}/<module>/copilot/mcp` or `/api/v1/<module>/copilot/mcp`.
2. **Domain Copilot Tools Class**: Implements domain queries and tool execution (`<Module>CopilotTools.php`).
3. **Alamia 360 Architecture Bridge**: Bridges semantic models, entities, and capabilities into `Alamia360` orchestrator.
4. **Contextual UI Drawer**: Slide-over AI assistant panel built into the React/Inertia workspace (`CopilotDrawer.tsx`).

---

## 2. Tool Definition Schema

Tool definitions must strictly follow the JSON Schema standard:

```php
public static function definitions(): array
{
    return [
        [
            'name' => 'travelos_get_booking',
            'description' => 'Retrieve detailed information for a specific booking by reference number or ID.',
            'inputSchema' => [
                'type' => 'object',
                'properties' => [
                    'reference_no' => [
                        'type' => 'string',
                        'description' => 'The booking reference number (e.g. BK-202609-XXXXX) or external ID.',
                    ],
                ],
                'required' => ['reference_no'],
            ],
        ],
    ];
}
```

---

## 3. Dispatching & Tool Execution

Tools are dispatched atomically with tenant context:

```php
public function execute(string $toolName, array $arguments, string $tenantId): array
{
    return match ($toolName) {
        'travelos_get_booking' => $this->getBooking($arguments['reference_no'], $tenantId),
        'travelos_create_lead' => $this->createLead($arguments, $tenantId),
        default => throw new \InvalidArgumentException("Unknown tool: {$toolName}"),
    };
}
```

---

## 4. MCP JSON-RPC 2.0 Controller Standard

The MCP endpoint accepts standard JSON-RPC 2.0 requests:
- `tools/list`: Returns all registered tool definitions and input schemas.
- `tools/call`: Executes a tool with `name` and `arguments`, returning a structured JSON result:

```php
public function handle(Request $request, string $tenant): JsonResponse
{
    $body = $request->json()->all();
    $method = $body['method'] ?? '';
    $id = $body['id'] ?? 1;

    if ($method === 'tools/list') {
        return response()->json([
            'jsonrpc' => '2.0',
            'id' => $id,
            'result' => [
                'tools' => TravelOSCopilotTools::definitions(),
            ],
        ]);
    }

    if ($method === 'tools/call') {
        $params = $body['params'] ?? [];
        $toolName = $params['name'] ?? '';
        $arguments = $params['arguments'] ?? [];

        $tools = app(TravelOSCopilotTools::class);
        $result = $tools->execute($toolName, $arguments, $tenant);

        return response()->json([
            'jsonrpc' => '2.0',
            'id' => $id,
            'result' => [
                'content' => [
                    [
                        'type' => 'text',
                        'text' => json_encode($result, JSON_PRETTY_PRINT),
                    ],
                ],
            ],
        ]);
    }

    return response()->json([
        'jsonrpc' => '2.0',
        'id' => $id,
        'error' => ['code' => -32601, 'message' => 'Method not found'],
    ], 404);
}
```

---

## 5. Security & Actor Resolution

- **Read vs Write Tools**: Destructive tools (`create_booking`, `record_payment`) must be audited.
- **Actor Resolution**: Resolve actor identity via `Actor::human($user->id, $user->role)` or `Actor::ai('travelos_copilot', 'copilot')`.
- **Tenant Context**: All queries in tools must enforce `where('tenant_id', $tenantId)` or run within initialized Stancl Tenancy context.
