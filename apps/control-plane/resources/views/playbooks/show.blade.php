@extends('layouts.app')

@section('title', $playbook->title . ' Playbook — ' . config('app.name'))

@section('content')
@php
    $vp = $playbook->verification_policy_json ?? [];
    $paths = $playbook->appointment_paths_json ?? [];
    $centers = ($playbook->catalog_json['centers'] ?? []);
    $statusClasses = match ($playbook->rollout_status) {
        'LIVE' => 'bg-emerald-50 text-emerald-700 border-emerald-200',
        'PILOT' => 'bg-amber-50 text-amber-800 border-amber-200',
        default => 'bg-gray-100 text-gray-600 border-gray-200',
    };
@endphp

<div class="bg-white border-b border-gray-100">
    <div class="max-w-7xl mx-auto py-10 px-4 sm:px-6 lg:px-8 flex flex-wrap items-start justify-between gap-4">
        <div>
            <div class="flex flex-wrap items-center gap-2">
                <a href="{{ route('playbooks.index') }}" class="text-sm font-medium text-gray-500 hover:text-gray-900">&larr; All Playbooks</a>
                <span class="text-gray-300">/</span>
                <code class="text-xs font-mono font-semibold text-primary bg-gray-100 px-2 py-0.5 rounded">{{ $playbook->route_code }}</code>
                <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border {{ $statusClasses }}">
                    {{ $playbook->rollout_status }}
                </span>
            </div>
            <h1 class="mt-3 text-3xl sm:text-4xl font-extrabold tracking-tight text-gray-900">
                {{ $playbook->title }}
            </h1>
            <p class="mt-2 text-sm text-gray-500 flex flex-wrap items-center gap-x-3 gap-y-1">
                <span>Portal: <a href="{{ $playbook->base_url }}" target="_blank" rel="noopener" class="text-primary underline hover:opacity-80">{{ $playbook->base_url }}</a></span>
                <span>&middot;</span>
                <span>Route Header: <code class="px-1.5 py-0.5 bg-gray-100 rounded text-xs">{{ $playbook->route_header ?: 'n/a' }}</code></span>
                <span>&middot;</span>
                <span>Synced {{ $playbook->synced_at?->diffForHumans() ?? 'never' }}</span>
            </p>
        </div>
        <div class="flex flex-wrap gap-3">
            <a href="{{ route('api.v1.playbooks.csv', $playbook->route_code) }}" class="btn-primary text-sm">Download CSV Template</a>
            <a href="/admin" class="btn-secondary text-sm">Admin Panel</a>
        </div>
    </div>
</div>

<div class="max-w-7xl mx-auto py-10 px-4 sm:px-6 lg:px-8 space-y-8">
    <!-- 1. Pre-Flight & Verification Policy -->
    <section class="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
        <h2 class="text-lg font-bold text-gray-900">1. Pre-Flight &amp; Verification Policy</h2>
        <div class="mt-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div class="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <div class="text-xs font-semibold uppercase tracking-wide text-gray-500">Verification Channels</div>
                <div class="mt-1 text-sm font-semibold text-gray-900">{{ implode(', ', $vp['channels'] ?? ['none']) }}</div>
            </div>
            <div class="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <div class="text-xs font-semibold uppercase tracking-wide text-gray-500">OTP Recipient</div>
                <div class="mt-1 text-sm font-semibold text-gray-900">{{ $vp['recipient_target'] ?? 'N/A (No inline OTP)' }}</div>
            </div>
            <div class="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <div class="text-xs font-semibold uppercase tracking-wide text-gray-500">Regenerate Cooldown</div>
                <div class="mt-1 text-sm font-semibold text-gray-900">{{ isset($vp['regenerate_cooldown_seconds']) ? $vp['regenerate_cooldown_seconds'].'s' : 'N/A' }}</div>
            </div>
            <div class="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <div class="text-xs font-semibold uppercase tracking-wide text-gray-500">Bookable Paths Ready</div>
                <div class="mt-1 text-sm font-semibold text-gray-900">{{ count($playbook->bookablePaths()) }} / {{ $playbook->totalPathsCount() }}</div>
            </div>
        </div>

        @if (!empty($vp['operator_hint']))
            <div class="mt-4 p-4 rounded-lg bg-amber-50 border border-amber-200 text-sm text-amber-900">
                <strong>Operator Hint:</strong> {{ $vp['operator_hint'] }}
            </div>
        @endif

        <p class="mt-3 text-xs text-gray-500">
            <strong>Multi-Account Rule:</strong> Use separate free Gmail accounts in the Console Account Pool (VFS does not support <code class="px-1 bg-gray-100 rounded">+</code> aliases and can block an email for 2+ hours on rapid OTP retries).
        </p>
    </section>

    <!-- 2. Verified Appointment Paths -->
    <section class="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
        <h2 class="text-lg font-bold text-gray-900">2. Verified Appointment Paths &amp; Exact Copyable Codes</h2>
        <div class="mt-4 overflow-x-auto">
            <table class="min-w-full divide-y divide-gray-200 text-sm">
                <thead class="bg-gray-50">
                <tr>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Center Code</th>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Category Code</th>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Sub-Category Code</th>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Status</th>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Auto-Bookable</th>
                    <th class="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Copy</th>
                </tr>
                </thead>
                <tbody class="divide-y divide-gray-100 bg-white">
                @forelse ($paths as $p)
                    @php
                        $st = strtoupper((string) ($p['status'] ?? 'PENDING'));
                        $badgeCls = match ($st) {
                            'E2E_VERIFIED' => 'bg-emerald-50 text-emerald-700 border-emerald-200',
                            'WORKFLOW_CAPTURED' => 'bg-amber-50 text-amber-800 border-amber-200',
                            default => 'bg-gray-100 text-gray-600 border-gray-200',
                        };
                        $copyTuple = implode(',', [
                            $playbook->route_code,
                            $p['center_code'] ?? '',
                            $p['appointment_type_code'] ?? '',
                            $p['sub_type_code'] ?? '',
                        ]);
                    @endphp
                    <tr class="hover:bg-gray-50">
                        <td class="px-4 py-3 font-mono text-xs text-gray-900">{{ $p['center_code'] ?? '' }}</td>
                        <td class="px-4 py-3 font-mono text-xs text-gray-900">{{ $p['appointment_type_code'] ?? '' }}</td>
                        <td class="px-4 py-3 font-mono text-xs text-gray-700">{{ $p['sub_type_code'] ?: '—' }}</td>
                        <td class="px-4 py-3">
                            <span class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold border {{ $badgeCls }}">{{ $st }}</span>
                        </td>
                        <td class="px-4 py-3">
                            @if (!empty($p['bookable']))
                                <span class="font-semibold text-emerald-700">YES</span>
                            @else
                                <span class="text-gray-400">Monitor Only</span>
                            @endif
                        </td>
                        <td class="px-4 py-3">
                            <button type="button" class="btn-secondary text-xs py-1 px-2.5" onclick="copyText('{{ addslashes($copyTuple) }}', this)">Copy</button>
                        </td>
                    </tr>
                @empty
                    <tr><td colspan="6" class="px-4 py-6 text-center text-gray-400">No Layer-2 appointment paths synced yet.</td></tr>
                @endforelse
                </tbody>
            </table>
        </div>
    </section>

    <!-- 3. Portal Center & Category Catalog -->
    @if (!empty($centers))
    <section class="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
        <h2 class="text-lg font-bold text-gray-900">3. Portal Center &amp; Category Catalog</h2>
        <div class="mt-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            @foreach ($centers as $center)
                <div class="bg-gray-50 border border-gray-200 rounded-lg p-4">
                    <div class="text-xs font-mono font-semibold text-primary">{{ $center['code'] ?? '' }}</div>
                    <div class="mt-1 font-semibold text-gray-900">{{ $center['name'] ?? '' }}</div>
                    @foreach ($center['categories'] ?? [] as $cat)
                        <div class="mt-3 text-xs text-gray-700">
                            <code class="px-1.5 py-0.5 bg-white border border-gray-200 rounded font-semibold">{{ $cat['code'] ?? '' }}</code>
                            <span class="ml-1 font-medium text-gray-900">{{ $cat['name'] ?? '' }}</span>
                            @if (!empty($cat['subcategories']))
                                <ul class="mt-1.5 ml-4 list-disc space-y-1 text-gray-600">
                                    @foreach ($cat['subcategories'] as $sub)
                                        <li><code class="px-1 bg-white border border-gray-200 rounded">{{ $sub['code'] ?? '' }}</code> {{ $sub['name'] ?? '' }}</li>
                                    @endforeach
                                </ul>
                            @endif
                        </div>
                    @endforeach
                </div>
            @endforeach
        </div>
    </section>
    @endif

    <!-- 4. Detailed Operator Runbook -->
    @if ($guideHtml !== '')
    <section class="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
        <h2 class="text-lg font-bold text-gray-900 mb-4">4. Detailed Operator Runbook</h2>
        <div class="space-y-4 text-sm text-gray-700 leading-relaxed [&_h1]:text-xl [&_h1]:font-bold [&_h1]:text-gray-900 [&_h2]:text-lg [&_h2]:font-bold [&_h2]:text-gray-900 [&_h2]:mt-6 [&_h3]:text-base [&_h3]:font-semibold [&_h3]:text-gray-900 [&_h3]:mt-4 [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_ol]:space-y-1.5 [&_code]:font-mono [&_code]:text-xs [&_code]:bg-gray-100 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_a]:text-primary [&_a]:underline [&_table]:w-full [&_table]:border [&_table]:border-gray-200 [&_th]:bg-gray-50 [&_th]:px-3 [&_th]:py-2 [&_th]:text-left [&_th]:text-xs [&_th]:font-semibold [&_td]:px-3 [&_td]:py-2 [&_td]:border-t [&_td]:border-gray-100">
            {!! $guideHtml !!}
        </div>
    </section>
    @endif
</div>

<script>
function copyText(text, btn) {
    navigator.clipboard.writeText(text).then(() => {
        const prev = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(() => { btn.textContent = prev; }, 1200);
    }).catch(() => {});
}
</script>
@endsection
