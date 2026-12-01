<?php

namespace App\PortalControl\Http\Controllers;

use App\PortalControl\Models\CountryPlaybook;
use Illuminate\Support\Str;
use Illuminate\View\View;

class PlaybookWebController
{
    public function index(): View
    {
        $playbooks = CountryPlaybook::query()
            ->orderByRaw("CASE rollout_status WHEN 'LIVE' THEN 0 WHEN 'PILOT' THEN 1 ELSE 2 END")
            ->orderBy('route_code')
            ->get();

        return view('playbooks.index', [
            'playbooks' => $playbooks,
        ]);
    }

    public function show(string $routeCode): View
    {
        $playbook = CountryPlaybook::where('route_code', $routeCode)->firstOrFail();
        $guideHtml = $playbook->operator_guide_md
            ? Str::markdown($playbook->operator_guide_md, ['html_input' => 'strip', 'allow_unsafe_links' => false])
            : '';

        return view('playbooks.show', [
            'playbook' => $playbook,
            'guideHtml' => $guideHtml,
        ]);
    }
}
