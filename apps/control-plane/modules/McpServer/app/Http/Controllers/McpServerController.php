<?php

namespace Modules\McpServer\Http\Controllers;

use App\Http\Controllers\Controller;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Modules\McpServer\Services\McpToolRegistry;

class McpServerController extends Controller
{
    public function __construct(private readonly McpToolRegistry $registry) {}

    /**
     * JSON-RPC 2.0 MCP endpoint (`POST /api/v1/mcp`) provided by Modules\McpServer.
     */
    public function handle(Request $request): JsonResponse
    {
        $expected = trim((string) (config('mcpserver.admin_token') ?: config('portal_control.mcp_admin_token', '')));
        $provided = trim((string) ($request->bearerToken() ?: $request->header('X-Alamia-Mcp-Token', '')));

        if ($expected === '' || ! hash_equals($expected, $provided)) {
            return response()->json([
                'jsonrpc' => '2.0',
                'id' => $request->input('id'),
                'error' => [
                    'code' => -32001,
                    'message' => 'Unauthorized MCP request (invalid or unset ALAMIA_MCP_ADMIN_TOKEN).',
                ],
            ], 401);
        }

        $id = $request->input('id');
        $method = (string) ($request->input('method') ?? 'tools/list');

        if ($method === 'initialize') {
            return response()->json([
                'jsonrpc' => '2.0',
                'id' => $id,
                'result' => [
                    'protocolVersion' => (string) config('mcpserver.protocol_version', '2024-11-05'),
                    'serverInfo' => [
                        'name' => 'alamia-control-plane-mcp',
                        'module' => 'McpServer',
                        'version' => '1.0.0',
                    ],
                    'capabilities' => [
                        'tools' => (object) [],
                    ],
                ],
            ]);
        }

        if ($method === 'tools/list') {
            return response()->json([
                'jsonrpc' => '2.0',
                'id' => $id,
                'result' => [
                    'tools' => $this->registry->definitions(),
                ],
            ]);
        }

        if ($method === 'tools/call') {
            $name = (string) ($request->input('params.name') ?? '');
            $arguments = (array) ($request->input('params.arguments') ?? []);

            if ($name === '') {
                return response()->json([
                    'jsonrpc' => '2.0',
                    'id' => $id,
                    'error' => ['code' => -32602, 'message' => 'params.name is required.'],
                ], 422);
            }

            $res = $this->registry->call($name, $arguments);
            $isError = isset($res['ok']) && $res['ok'] === false;

            return response()->json([
                'jsonrpc' => '2.0',
                'id' => $id,
                'result' => [
                    'content' => [
                        [
                            'type' => 'text',
                            'text' => json_encode($res, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES),
                        ],
                    ],
                    'isError' => $isError,
                    'data' => $res,
                ],
            ]);
        }

        return response()->json([
            'jsonrpc' => '2.0',
            'id' => $id,
            'error' => ['code' => -32601, 'message' => "Method '{$method}' not found."],
        ], 404);
    }
}
