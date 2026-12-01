<?php

declare(strict_types=1);

use Nwidart\Modules\Facades\Module;

test('modules can be discovered and registered', function () {
    expect(Module::has('TravelOS'))->toBeTrue()
        ->and(Module::has('CRM'))->toBeTrue();

    $travelos = Module::find('TravelOS');
    expect($travelos)->not->toBeNull()
        ->and($travelos->isEnabled())->toBeTrue();
});
