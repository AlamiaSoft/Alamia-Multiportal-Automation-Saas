<?php

namespace App\PortalControl\Http\Controllers;

use App\PortalControl\Models\CountryPlaybook;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Response;

class PlaybookApiController
{
    public function index(): JsonResponse
    {
        $items = CountryPlaybook::query()
            ->orderByRaw("CASE rollout_status WHEN 'LIVE' THEN 0 WHEN 'PILOT' THEN 1 ELSE 2 END")
            ->orderBy('route_code')
            ->get()
            ->map(fn (CountryPlaybook $pb): array => [
                'route_code' => $pb->route_code,
                'title' => $pb->title,
                'provider_code' => $pb->provider_code,
                'rollout_status' => $pb->rollout_status,
                'workflow_version' => $pb->workflow_version,
                'base_url' => $pb->base_url,
                'route_header' => $pb->route_header,
                'bookable_paths_count' => count($pb->bookablePaths()),
                'total_paths_count' => $pb->totalPathsCount(),
                'synced_at' => $pb->synced_at?->toIso8601String(),
                'web_url' => url("/playbooks/{$pb->route_code}"),
            ]);

        return response()->json(['count' => $items->count(), 'playbooks' => $items]);
    }

    public function show(string $routeCode): JsonResponse
    {
        $pb = CountryPlaybook::where('route_code', $routeCode)->firstOrFail();

        return response()->json([
            'route_code' => $pb->route_code,
            'title' => $pb->title,
            'provider_code' => $pb->provider_code,
            'rollout_status' => $pb->rollout_status,
            'workflow_version' => $pb->workflow_version,
            'base_url' => $pb->base_url,
            'route_header' => $pb->route_header,
            'catalog' => $pb->catalog_json ?? [],
            'appointment_paths' => $pb->appointment_paths_json ?? [],
            'verification_policy' => $pb->verification_policy_json ?? [],
            'workflow_steps' => $pb->workflow_steps_json ?? [],
            'operator_guide_md' => $pb->operator_guide_md ?? '',
            'synced_at' => $pb->synced_at?->toIso8601String(),
        ]);
    }

    public function downloadCsv(string $routeCode): Response
    {
        $pb = CountryPlaybook::where('route_code', $routeCode)->firstOrFail();

        return response($pb->sample_csv ?: '', 200, [
            'Content-Type' => 'text/csv; charset=utf-8',
            'Content-Disposition' => "attachment; filename=alamia-{$pb->route_code}-template.csv",
        ]);
    }
}
