<?php

use App\Models\Marketing\Branding;
use App\Models\Marketing\HeroSection;
use App\Models\Marketing\SiteFeature;
use App\Models\Marketing\MarketingPlan;
use App\Models\Marketing\MarketingPlanFeature;
use App\Models\Marketing\Testimonial;
use App\Models\Marketing\Faq;
use App\Models\Marketing\NavItem;
use App\Models\Marketing\FooterSection;
use App\Models\Marketing\SeoSetting;

it('can create and retrieve a Branding singleton', function () {
    $branding = Branding::singleton();
    expect($branding->app_name)->toBe(config('app.name', 'Alamia'));
    
    $branding->update(['app_name' => 'New Name']);
    expect(Branding::singleton()->app_name)->toBe('New Name');
});

it('can create and retrieve a HeroSection singleton', function () {
    $hero = HeroSection::singleton();
    expect($hero->headline)->toBe('Build Your SaaS Faster');
});

it('can create a SiteFeature', function () {
    $feature = SiteFeature::create([
        'icon' => 'icon-code',
        'title' => 'Test Feature',
        'description' => 'Test description',
    ]);
    expect($feature->title)->toBe('Test Feature');
});

it('can create a MarketingPlan with features', function () {
    $plan = MarketingPlan::create([
        'name' => 'Starter',
        'slug' => 'starter',
        'price' => 10,
        'billing_period' => 'month',
    ]);
    
    $plan->features()->create(['feature' => 'Test Feature 1']);
    
    expect($plan->name)->toBe('Starter');
    expect($plan->features)->toHaveCount(1);
});

it('can create a Testimonial', function () {
    $testimonial = Testimonial::create([
        'name' => 'John Doe',
        'quote' => 'Great product!',
    ]);
    expect($testimonial->name)->toBe('John Doe');
});

it('can create a Faq', function () {
    $faq = Faq::create([
        'question' => 'How does it work?',
        'answer' => 'Like magic.',
    ]);
    expect($faq->question)->toBe('How does it work?');
});

it('can create NavItems for header and footer', function () {
    NavItem::create(['label' => 'Header Link', 'url' => '#', 'location' => 'header']);
    NavItem::create(['label' => 'Footer Link', 'url' => '#', 'location' => 'footer']);
    
    expect(NavItem::header()->count())->toBe(1);
    expect(NavItem::footer()->count())->toBe(1);
});

it('can create a FooterSection with JSON links', function () {
    $section = FooterSection::create([
        'title' => 'Legal',
        'links' => [['label' => 'Privacy', 'url' => '/privacy']],
    ]);
    
    expect($section->title)->toBe('Legal');
    expect($section->links[0]['label'])->toBe('Privacy');
});

it('can create and retrieve a SeoSetting singleton', function () {
    $seo = SeoSetting::singleton();
    expect($seo->robots)->toBe('index, follow');
});
