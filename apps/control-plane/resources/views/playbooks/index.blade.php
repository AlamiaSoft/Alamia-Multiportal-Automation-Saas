@extends('layouts.app')

@section('title', 'Alamia Live Country Playbooks — ' . config('app.name'))

@section('content')
<div class="bg-white border-b border-gray-100">
    <div class="max-w-7xl mx-auto py-12 px-4 sm:px-6 lg:px-8 flex flex-wrap items-end justify-between gap-4">
        <div>
            <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200">
                Starter Vertical #1 &middot; Travel &amp; Tourism
            </span>
            <h1 class="mt-3 text-3xl sm:text-4xl font-extrabold tracking-tight text-gray-900">
                Alamia Live Country Playbooks
            </h1>
            <p class="mt-2 text-lg text-gray-500 max-w-2xl">
                Verified appointment paths, exact portal catalog codes, OTP rules, CSV templates, and step-by-step operator runbooks synced directly from our domain packs.
            </p>
        </div>
        <div class="flex flex-wrap gap-3">
            <button id="pwa-install-btn" type="button" class="btn-secondary text-sm hidden">Install App</button>
            <a href="/admin" class="btn-primary text-sm">Admin Console</a>
        </div>
    </div>
</div>

<div class="max-w-7xl mx-auto py-12 px-4 sm:px-6 lg:px-8">
    @if ($playbooks->isEmpty())
        <div class="bg-white border border-gray-200 rounded-xl p-8 text-center">
            <p class="font-semibold text-gray-900">No country playbooks synced yet.</p>
            <p class="mt-1 text-sm text-gray-500">Run <code class="px-1.5 py-0.5 bg-gray-100 rounded text-xs">php artisan alamia:sync-playbooks</code> to import route catalogs and country playbooks.</p>
        </div>
    @else
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            @foreach ($playbooks as $pb)
                @php
                    $statusClasses = match ($pb->rollout_status) {
                        'LIVE' => 'bg-emerald-50 text-emerald-700 border-emerald-200',
                        'PILOT' => 'bg-amber-50 text-amber-800 border-amber-200',
                        default => 'bg-gray-100 text-gray-600 border-gray-200',
                    };
                    $bookableCount = count($pb->bookablePaths());
                    $totalCount = $pb->totalPathsCount();
                @endphp
                <article class="bg-white border border-gray-200 rounded-xl p-6 shadow-sm hover:border-primary hover:shadow-md transition-all flex flex-col">
                    <div class="flex items-center justify-between gap-2">
                        <code class="text-xs font-mono font-semibold text-primary bg-gray-100 px-2 py-1 rounded">{{ $pb->route_code }}</code>
                        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border {{ $statusClasses }}">
                            {{ $pb->rollout_status }}
                        </span>
                    </div>

                    <h2 class="mt-4 text-lg font-bold text-gray-900">{{ $pb->title }}</h2>

                    <div class="mt-2 text-sm text-gray-600 flex items-center gap-2">
                        <span>Bookable paths: <strong class="text-gray-900">{{ $bookableCount }} / {{ $totalCount }}</strong></span>
                        <span class="text-gray-300">&middot;</span>
                        <span class="text-gray-500">v{{ $pb->workflow_version }}</span>
                    </div>

                    <p class="mt-2 text-xs text-gray-400 break-all">{{ $pb->base_url }}</p>

                    <div class="mt-6 pt-4 border-t border-gray-100 flex items-center gap-3 mt-auto">
                        <a href="{{ route('playbooks.show', $pb->route_code) }}" class="btn-primary text-sm flex-1 text-center">
                            Open Playbook
                        </a>
                        <a href="{{ route('api.v1.playbooks.csv', $pb->route_code) }}" class="btn-secondary text-sm">
                            CSV
                        </a>
                    </div>
                </article>
            @endforeach
        </div>
    @endif

    <p class="mt-10 text-xs text-gray-400">
        Synced directly from canonical <code class="px-1 py-0.5 bg-gray-100 rounded">domains/visa-appointments/</code> route definitions and country playbooks. Zero PII stored.
    </p>
</div>

<script>
let deferredPrompt = null;
window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    const btn = document.getElementById('pwa-install-btn');
    if (btn) {
        btn.classList.remove('hidden');
        btn.onclick = async () => { deferredPrompt.prompt(); deferredPrompt = null; btn.classList.add('hidden'); };
    }
});
</script>
@endsection
