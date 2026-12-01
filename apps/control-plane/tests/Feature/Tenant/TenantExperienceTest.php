<?php

use Alamia\Core\Kernel\Experience\Facades\Experience;
use Alamia\Core\Kernel\Experience\DTOs\NavigationItem;
use Alamia\Core\Kernel\Experience\Adapters\FilamentAdapter;
use Alamia\Core\Tenant\Models\Tenant;
use Alamia\Core\Tenant\Models\TenantModule;



beforeEach(function () {
    // Reset registries before each test
    Experience::resolveContributions();
});

test('experience facade registrations are retrieved correctly', function () {
    Experience::navigation()->tenant()->create('crm-dashboard', 'CRM Dashboard')
        ->group('CRM')
        ->priority(10);

    $items = Experience::navigation()->forScope('tenant');
    $labels = collect($items)->map(fn($item) => $item->getLabel())->toArray();
    
    expect($labels)->toContain('CRM Dashboard');
});

test('filament adapter translates navigation item correctly', function () {
    Experience::navigation()->tenant()->create('billing-page', 'Plan & Billing')
        ->group('Settings')
        ->priority(50);

    $filamentItems = FilamentAdapter::getNavigationItems('tenant');
    $matched = collect($filamentItems)->first(fn($item) => $item->getLabel() === 'Plan & Billing');

    expect($matched)->not->toBeNull();
    expect($matched->getGroup())->toBe('Settings');
});

test('filament adapter respects visibility condition check', function () {
    Experience::navigation()->tenant()->create('hidden-page', 'Hidden')
        ->visible(false);

    $filamentItems = FilamentAdapter::getNavigationItems('tenant');
    $matched = collect($filamentItems)->first(fn($item) => $item->getLabel() === 'Hidden');

    expect($matched)->toBeNull();
});
