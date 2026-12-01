<?php

namespace Modules\McpServer\Services;

use App\Models\Marketing\Branding;
use App\Models\Marketing\Faq;
use App\Models\Marketing\FooterSection;
use App\Models\Marketing\HeroSection;
use App\Models\Marketing\MarketingPlan;
use App\Models\Marketing\NavItem;
use App\Models\Marketing\SeoSetting;
use App\Models\Marketing\SiteFeature;
use App\Models\Marketing\Testimonial;
use Illuminate\Support\Facades\DB;

class MarketingMcpToolSet
{
    public function definitions(): array
    {
        return [
            [
                'name' => 'marketing_get_snapshot',
                'description' => 'Read the full public marketing site CMS content (branding, hero, SEO, features, pricing plans, FAQs, testimonials, navigation, footer).',
                'inputSchema' => ['type' => 'object', 'properties' => (object) []],
            ],
            [
                'name' => 'marketing_update_branding',
                'description' => 'Update site branding (app_name, tagline, colors, footer_copyright, social links).',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'app_name' => ['type' => 'string'],
                        'tagline' => ['type' => 'string'],
                        'primary_color' => ['type' => 'string'],
                        'secondary_color' => ['type' => 'string'],
                        'accent_color' => ['type' => 'string'],
                        'footer_copyright' => ['type' => 'string'],
                    ],
                ],
            ],
            [
                'name' => 'marketing_update_hero',
                'description' => 'Update landing page hero section (headline, sub_headline, primary/secondary CTA text & URLs).',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'headline' => ['type' => 'string'],
                        'sub_headline' => ['type' => 'string'],
                        'primary_cta_text' => ['type' => 'string'],
                        'primary_cta_url' => ['type' => 'string'],
                        'secondary_cta_text' => ['type' => 'string'],
                        'secondary_cta_url' => ['type' => 'string'],
                        'is_active' => ['type' => 'boolean'],
                    ],
                ],
            ],
            [
                'name' => 'marketing_update_seo',
                'description' => 'Update SEO settings (site_title, meta_description, robots, canonical_url).',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'site_title' => ['type' => 'string'],
                        'meta_description' => ['type' => 'string'],
                        'robots' => ['type' => 'string'],
                        'canonical_url' => ['type' => 'string'],
                    ],
                ],
            ],
            [
                'name' => 'marketing_replace_features',
                'description' => 'Replace the public site feature cards with a new ordered list.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['features'],
                    'properties' => ['features' => ['type' => 'array']],
                ],
            ],
            [
                'name' => 'marketing_replace_plans',
                'description' => 'Replace public pricing plans and their feature bullets.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['plans'],
                    'properties' => ['plans' => ['type' => 'array']],
                ],
            ],
            [
                'name' => 'marketing_replace_faqs',
                'description' => 'Replace public site FAQ items.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['faqs'],
                    'properties' => ['faqs' => ['type' => 'array']],
                ],
            ],
            [
                'name' => 'marketing_replace_testimonials',
                'description' => 'Replace public site testimonials.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['testimonials'],
                    'properties' => ['testimonials' => ['type' => 'array']],
                ],
            ],
            [
                'name' => 'marketing_replace_nav_items',
                'description' => 'Replace header/footer navigation items.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['items'],
                    'properties' => ['items' => ['type' => 'array']],
                ],
            ],
            [
                'name' => 'marketing_replace_footer_sections',
                'description' => 'Replace footer link columns.',
                'inputSchema' => [
                    'type' => 'object',
                    'required' => ['sections'],
                    'properties' => ['sections' => ['type' => 'array']],
                ],
            ],
        ];
    }

    public function handles(string $name): bool
    {
        return str_starts_with($name, 'marketing_');
    }

    public function call(string $name, array $args): array
    {
        return match ($name) {
            'marketing_get_snapshot' => $this->getSnapshot(),
            'marketing_update_branding' => $this->updateBranding($args),
            'marketing_update_hero' => $this->updateHero($args),
            'marketing_update_seo' => $this->updateSeo($args),
            'marketing_replace_features' => $this->replaceFeatures($args),
            'marketing_replace_plans' => $this->replacePlans($args),
            'marketing_replace_faqs' => $this->replaceFaqs($args),
            'marketing_replace_testimonials' => $this->replaceTestimonials($args),
            'marketing_replace_nav_items' => $this->replaceNavItems($args),
            'marketing_replace_footer_sections' => $this->replaceFooterSections($args),
            default => ['ok' => false, 'error' => "Unknown marketing MCP tool '{$name}'."],
        };
    }

    private function getSnapshot(): array
    {
        return [
            'ok' => true,
            'branding' => Branding::singleton()->toArray(),
            'hero' => HeroSection::singleton()->toArray(),
            'seo' => SeoSetting::singleton()->toArray(),
            'features' => SiteFeature::orderBy('sort_order')->get()->toArray(),
            'plans' => MarketingPlan::with('features')->orderBy('sort_order')->get()->toArray(),
            'faqs' => Faq::orderBy('sort_order')->get()->toArray(),
            'testimonials' => Testimonial::orderBy('sort_order')->get()->toArray(),
            'nav_items' => NavItem::orderBy('sort_order')->get()->toArray(),
            'footer_sections' => FooterSection::orderBy('sort_order')->get()->toArray(),
        ];
    }

    private function updateBranding(array $args): array
    {
        $branding = Branding::singleton();
        $allowed = array_intersect_key($args, array_flip([
            'app_name', 'tagline', 'primary_color', 'secondary_color', 'accent_color',
            'footer_copyright', 'facebook_url', 'twitter_url', 'linkedin_url',
            'instagram_url', 'youtube_url', 'github_url',
        ]));
        $branding->update($allowed);

        return ['ok' => true, 'branding' => $branding->fresh()->toArray()];
    }

    private function updateHero(array $args): array
    {
        $hero = HeroSection::singleton();
        $allowed = array_intersect_key($args, array_flip([
            'headline', 'sub_headline', 'primary_cta_text', 'primary_cta_url',
            'secondary_cta_text', 'secondary_cta_url', 'video_url', 'is_active',
        ]));
        $hero->update($allowed);

        return ['ok' => true, 'hero' => $hero->fresh()->toArray()];
    }

    private function updateSeo(array $args): array
    {
        $seo = SeoSetting::singleton();
        $allowed = array_intersect_key($args, array_flip([
            'site_title', 'meta_description', 'og_image', 'twitter_image',
            'analytics_id', 'google_verification', 'robots', 'canonical_url',
        ]));
        $seo->update($allowed);

        return ['ok' => true, 'seo' => $seo->fresh()->toArray()];
    }

    private function replaceFeatures(array $args): array
    {
        $items = $args['features'] ?? [];
        if (! is_array($items)) {
            return ['ok' => false, 'error' => 'features must be an array.'];
        }

        $defaultIcon = '<svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>';

        DB::transaction(function () use ($items, $defaultIcon): void {
            SiteFeature::query()->delete();
            foreach (array_values($items) as $idx => $item) {
                SiteFeature::create([
                    'icon' => (string) ($item['icon'] ?? $defaultIcon),
                    'title' => (string) ($item['title'] ?? ''),
                    'description' => (string) ($item['description'] ?? ''),
                    'sort_order' => (int) ($item['sort_order'] ?? ($idx + 1)),
                    'is_active' => (bool) ($item['is_active'] ?? true),
                ]);
            }
        });

        return ['ok' => true, 'count' => SiteFeature::count()];
    }

    private function replacePlans(array $args): array
    {
        $plans = $args['plans'] ?? [];
        if (! is_array($plans)) {
            return ['ok' => false, 'error' => 'plans must be an array.'];
        }

        DB::transaction(function () use ($plans): void {
            MarketingPlan::query()->each(fn (MarketingPlan $p) => $p->features()->delete());
            MarketingPlan::query()->delete();

            foreach (array_values($plans) as $idx => $planData) {
                $plan = MarketingPlan::create([
                    'name' => (string) ($planData['name'] ?? ''),
                    'slug' => (string) ($planData['slug'] ?? ('plan-'.($idx + 1))),
                    'price' => $planData['price'] ?? 0,
                    'billing_period' => (string) ($planData['billing_period'] ?? 'booking'),
                    'description' => (string) ($planData['description'] ?? ''),
                    'badge' => $planData['badge'] ?? null,
                    'button_text' => (string) ($planData['button_text'] ?? 'Get Started'),
                    'button_url' => (string) ($planData['button_url'] ?? '/playbooks'),
                    'is_popular' => (bool) ($planData['is_popular'] ?? false),
                    'sort_order' => (int) ($planData['sort_order'] ?? ($idx + 1)),
                    'is_active' => (bool) ($planData['is_active'] ?? true),
                ]);

                foreach (array_values($planData['features'] ?? []) as $fIdx => $feat) {
                    $label = is_array($feat) ? (string) ($feat['feature'] ?? '') : (string) $feat;
                    $included = is_array($feat) ? (bool) ($feat['included'] ?? true) : true;
                    $plan->features()->create([
                        'feature' => $label,
                        'included' => $included,
                        'sort_order' => $fIdx + 1,
                    ]);
                }
            }
        });

        return ['ok' => true, 'count' => MarketingPlan::count()];
    }

    private function replaceFaqs(array $args): array
    {
        $faqs = $args['faqs'] ?? [];
        if (! is_array($faqs)) {
            return ['ok' => false, 'error' => 'faqs must be an array.'];
        }

        DB::transaction(function () use ($faqs): void {
            Faq::query()->delete();
            foreach (array_values($faqs) as $idx => $f) {
                Faq::create([
                    'question' => (string) ($f['question'] ?? ''),
                    'answer' => (string) ($f['answer'] ?? ''),
                    'sort_order' => (int) ($f['sort_order'] ?? ($idx + 1)),
                    'is_active' => (bool) ($f['is_active'] ?? true),
                ]);
            }
        });

        return ['ok' => true, 'count' => Faq::count()];
    }

    private function replaceTestimonials(array $args): array
    {
        $items = $args['testimonials'] ?? [];
        if (! is_array($items)) {
            return ['ok' => false, 'error' => 'testimonials must be an array.'];
        }

        DB::transaction(function () use ($items): void {
            Testimonial::query()->delete();
            foreach (array_values($items) as $idx => $t) {
                Testimonial::create([
                    'name' => (string) ($t['name'] ?? ''),
                    'company' => (string) ($t['company'] ?? ''),
                    'position' => (string) ($t['position'] ?? ''),
                    'rating' => (int) ($t['rating'] ?? 5),
                    'quote' => (string) ($t['quote'] ?? ''),
                    'sort_order' => (int) ($t['sort_order'] ?? ($idx + 1)),
                    'is_active' => (bool) ($t['is_active'] ?? true),
                ]);
            }
        });

        return ['ok' => true, 'count' => Testimonial::count()];
    }

    private function replaceNavItems(array $args): array
    {
        $items = $args['items'] ?? [];
        if (! is_array($items)) {
            return ['ok' => false, 'error' => 'items must be an array.'];
        }

        DB::transaction(function () use ($items): void {
            NavItem::query()->delete();
            foreach (array_values($items) as $idx => $n) {
                NavItem::create([
                    'label' => (string) ($n['label'] ?? ''),
                    'url' => (string) ($n['url'] ?? '/'),
                    'location' => (string) ($n['location'] ?? 'header'),
                    'target' => (string) ($n['target'] ?? '_self'),
                    'sort_order' => (int) ($n['sort_order'] ?? ($idx + 1)),
                    'is_active' => (bool) ($n['is_active'] ?? true),
                ]);
            }
        });

        return ['ok' => true, 'count' => NavItem::count()];
    }

    private function replaceFooterSections(array $args): array
    {
        $sections = $args['sections'] ?? [];
        if (! is_array($sections)) {
            return ['ok' => false, 'error' => 'sections must be an array.'];
        }

        DB::transaction(function () use ($sections): void {
            FooterSection::query()->delete();
            foreach (array_values($sections) as $idx => $s) {
                FooterSection::create([
                    'title' => (string) ($s['title'] ?? ''),
                    'links' => is_array($s['links'] ?? null) ? $s['links'] : [],
                    'sort_order' => (int) ($s['sort_order'] ?? ($idx + 1)),
                ]);
            }
        });

        return ['ok' => true, 'count' => FooterSection::count()];
    }
}
