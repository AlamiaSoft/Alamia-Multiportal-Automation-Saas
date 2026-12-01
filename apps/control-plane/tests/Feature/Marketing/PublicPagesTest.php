<?php

use App\Models\Marketing\Branding;
use App\Models\Marketing\HeroSection;
use App\Models\Marketing\SeoSetting;
use Database\Seeders\MarketingSeeder;
use function Pest\Laravel\get;
use function Pest\Laravel\seed;

beforeEach(function () {
    // Run the marketing seeder to ensure all data exists for the public pages
    seed(MarketingSeeder::class);
});

it('can load the home page', function () {
    get(route('home'))
        ->assertOk()
        ->assertViewIs('marketing.home')
        ->assertSee(Branding::singleton()->app_name);
});

it('can load the features page', function () {
    get(route('features'))
        ->assertOk()
        ->assertViewIs('marketing.features');
});

it('can load the pricing page', function () {
    get(route('pricing'))
        ->assertOk()
        ->assertViewIs('marketing.pricing');
});

it('can load the contact page', function () {
    get(route('contact'))
        ->assertOk()
        ->assertViewIs('marketing.contact');
});

it('can load the privacy policy page', function () {
    get(route('privacy'))
        ->assertOk()
        ->assertViewIs('marketing.privacy');
});

it('can load the terms of service page', function () {
    get(route('terms'))
        ->assertOk()
        ->assertViewIs('marketing.terms');
});

it('can load the login page', function () {
    get(route('login'))
        ->assertOk()
        ->assertViewIs('auth.login');
});

it('can load the registration page', function () {
    get(route('register'))
        ->assertOk()
        ->assertViewIs('auth.register');
});
