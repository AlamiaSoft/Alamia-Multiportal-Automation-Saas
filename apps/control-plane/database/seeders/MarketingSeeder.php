<?php

namespace Database\Seeders;

use App\Models\Marketing\Branding;
use App\Models\Marketing\Faq;
use App\Models\Marketing\FooterSection;
use App\Models\Marketing\HeroSection;
use App\Models\Marketing\MarketingPlan;
use App\Models\Marketing\NavItem;
use App\Models\Marketing\SeoSetting;
use App\Models\Marketing\SiteFeature;
use Illuminate\Database\Seeder;

class MarketingSeeder extends Seeder
{
    public function run(): void
    {
        $branding = Branding::singleton();
        if ($branding->tagline === 'The SaaS Platform Starter') {
            $branding->update([
                'app_name' => 'Alamia Automate',
                'tagline' => 'Multi-Portal Workflow Automation Across Verticals — Starting with Travel & Visa Appointments',
                'primary_color' => '#0f172a',
                'secondary_color' => '#334155',
                'accent_color' => '#f59e0b',
                'footer_copyright' => 'AlamiaSoft. All rights reserved.',
            ]);
        }

        $hero = HeroSection::singleton();
        if ($hero->headline === 'Build Your SaaS Faster') {
            $hero->update([
                'headline' => 'Automate Complex Portals Across Every Vertical',
                'sub_headline' => 'Alamia Automate turns real browser workflows into verified, policy-bounded automations—with zero-PII discovery, unified OTP routing, and server-side quota governance. Live today for Travel & Tourism visa appointments, engineered to expand to any portal-driven industry.',
                'primary_cta_text' => 'Explore Travel Playbooks',
                'primary_cta_url' => '/playbooks',
                'secondary_cta_text' => 'How the Platform Works',
                'secondary_cta_url' => '/features',
                'is_active' => true,
            ]);
        }

        $seo = SeoSetting::singleton();
        $seo->update([
            'site_title' => 'Alamia Automate — Multi-Portal Workflow Automation Platform',
            'meta_description' => 'Turn complex third-party web portals into verified, policy-bounded automations. Built for multiple industry verticals—live today for Travel & Tourism visa appointments (VFS Global Japan, Netherlands, Hungary, Austria).',
            'robots' => 'noindex, nofollow',
        ]);

        if (SiteFeature::count() === 0) {
            $features = [
                ['Domain-Agnostic Multi-Vertical Core', 'Separate reusable workflow discovery, execution, and quota governance from pluggable vertical Domain Packs—launch new industries without rewriting the engine.'],
                ['Zero-PII Browser Discovery Studio', 'Record real portal workflows in Chrome with automatic redaction of credentials, OTPs, and personal data before reconstructing verified executable specs.'],
                ['Starter Vertical Live: Travel & Visa Appointments', 'Production-verified 3-layer playbooks for VFS Global Japan (Islamabad live), Netherlands, Hungary/Estonia/Lithuania, and Austria—never guessing unverified paths.'],
                ['Policy-Bounded State-Machine Execution', 'Handles dynamic portal timers, deduplicated slot polling, and multi-account browser isolation while escalating cleanly to human operators for CAPTCHAs and payments.'],
                ['Unified Email & SMS OTP Gateway', 'Deterministic portal-URL matching, encrypted short-TTL storage, per-mailbox anti-throttle locks, and instant manual operator fallback.'],
                ['Quota-Governed Control Plane & MCP', 'Manage agency quotas, live booking references, country rollouts, and CMS content from a PWA-ready multi-tenant Control Plane with built-in MCP automation.'],
            ];
            $icon = '<svg class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>';
            foreach ($features as $idx => [$title, $desc]) {
                SiteFeature::create(['icon' => $icon, 'title' => $title, 'description' => $desc, 'sort_order' => $idx + 1, 'is_active' => true]);
            }
        }

        if (MarketingPlan::count() === 0) {
            $plans = [
                [
                    'name' => 'Direct Applicant — Travel Pilot',
                    'slug' => 'direct-travel-pilot',
                    'price' => 35,
                    'billing_period' => 'confirmed booking',
                    'description' => 'For individual applicants using our Travel & Appointments vertical (on top of official pass-through portal fees).',
                    'badge' => 'Pay on Success',
                    'button_text' => 'View Supported Countries',
                    'button_url' => '/playbooks',
                    'is_popular' => false,
                    'features' => [
                        'Supported VFS Global routes (Japan live; NL/HU/AT rolling out)',
                        'Automated slot monitoring & booking up to payment',
                        'Verified RequestRefNo handoff',
                        'Zero platform fee if no appointment is confirmed',
                    ],
                ],
                [
                    'name' => 'Travel Agency Desk (B2B)',
                    'slug' => 'travel-agency-b2b',
                    'price' => 25,
                    'billing_period' => 'confirmed booking',
                    'description' => 'For travel agencies managing recurring client queues (volume discounts down to $13/booking).',
                    'badge' => 'Pilot Open',
                    'button_text' => 'Start Agency Pilot',
                    'button_url' => '/contact',
                    'is_popular' => true,
                    'features' => [
                        'Per-country booking quotas deducted strictly on payment success',
                        'N isolated portal accounts per country (429001 & OTP-block protection)',
                        'Automated Email OTP routing + Manual HITL fallback',
                        'Live browser country playbooks & authorized center fallbacks',
                    ],
                ],
                [
                    'name' => 'Custom Vertical & Enterprise',
                    'slug' => 'custom-vertical-enterprise',
                    'price' => 0,
                    'billing_period' => 'custom quote',
                    'description' => 'For high-volume agencies (75+ bookings/mo) or enterprises onboarding a new portal vertical.',
                    'badge' => 'Multi-Vertical',
                    'button_text' => 'Contact Sales',
                    'button_url' => '/contact',
                    'is_popular' => false,
                    'features' => [
                        'Dedicated 24/7 cloud worker nodes & residential proxy isolation',
                        'Custom Domain Pack onboarding via Discovery Studio',
                        'Catch-all domain OTP & SMS gateway scaling',
                        'Multi-tenant API + MCP integration',
                    ],
                ],
            ];
            foreach ($plans as $idx => $p) {
                $feats = $p['features'];
                unset($p['features']);
                $plan = MarketingPlan::create(array_merge($p, ['sort_order' => $idx + 1, 'is_active' => true]));
                foreach ($feats as $fIdx => $fLabel) {
                    $plan->features()->create(['feature' => $fLabel, 'included' => true, 'sort_order' => $fIdx + 1]);
                }
            }
        }

        if (Faq::count() === 0) {
            $faqs = [
                ['What verticals does Alamia Automate support?', 'Alamia Automate is a domain-agnostic multi-portal automation platform built around pluggable Domain Packs. Our first live commercial vertical is Travel & Tourism — Embassy & Visa Appointments (starting with [VFS Global Japan](/playbooks/vfs-pk-jp), followed by [Netherlands](/playbooks/vfs-pk-nl), [Hungary](/playbooks/vfs-pk-hu), and [Austria](/playbooks/vfs-pk-at)). Additional portal-driven verticals can be onboarded via Discovery Studio—[contact us](/contact) to discuss a new portal.'],
                ['Where can operators check supported countries and verified booking paths?', 'Browse [Live Country Playbooks](/playbooks) for real-time rollout status, verified center/category combinations, exact CSV codes, and step-by-step operator runbooks (start with the [VFS Global Japan Playbook](/playbooks/vfs-pk-jp)).'],
                ['Do we pay if no appointment is secured?', 'No. On our Travel & Appointments vertical, booking quotas and platform charges are deducted strictly after a booking completes payment cleanly. Failed or no-slot attempts release reserved quota automatically—see [Pricing](/pricing) for tiers.'],
                ['Are official embassy or portal service fees included in Alamia\'s pricing?', 'No. Upstream portal fees (for example, PKR 3,500 / ~$12.50 VFS service fee for [VFS Global Japan](/playbooks/vfs-pk-jp)) and embassy fees are 100% pass-through and paid directly on the portal\'s official payment gateway.'],
                ['How does Alamia protect credentials, personal data, and payment checkpoints?', 'Discovery Studio strips secrets and PII before export, portal passwords and OTPs are encrypted at rest, and execution halts strictly at the live payment checkpoint (STOPPED_BEFORE_PAYMENT) with full RequestRefNo audit logging. Learn more on [Platform Capabilities](/features).'],
            ];
            foreach ($faqs as $idx => [$q, $a]) {
                Faq::create(['question' => $q, 'answer' => $a, 'sort_order' => $idx + 1, 'is_active' => true]);
            }
        }

        if (NavItem::count() === 0) {
            NavItem::create(['label' => 'Platform', 'url' => '/features', 'location' => 'header', 'sort_order' => 1, 'is_active' => true]);
            NavItem::create(['label' => 'Travel & Appointments', 'url' => '/playbooks', 'location' => 'header', 'sort_order' => 2, 'is_active' => true]);
            NavItem::create(['label' => 'Pricing', 'url' => '/pricing', 'location' => 'header', 'sort_order' => 3, 'is_active' => true]);
            NavItem::create(['label' => 'Contact', 'url' => '/contact', 'location' => 'header', 'sort_order' => 4, 'is_active' => true]);
        }

        if (FooterSection::count() === 0) {
            FooterSection::create([
                'title' => 'Platform',
                'links' => [
                    ['label' => 'Platform Capabilities', 'url' => '/features'],
                    ['label' => 'Live Playbooks', 'url' => '/playbooks'],
                    ['label' => 'Pricing', 'url' => '/pricing'],
                ],
                'sort_order' => 1,
            ]);
            FooterSection::create([
                'title' => 'Starter Vertical (Travel)',
                'links' => [
                    ['label' => 'Visa Appointments Overview', 'url' => '/playbooks'],
                    ['label' => 'VFS Global Japan Playbook', 'url' => '/playbooks/vfs-pk-jp'],
                    ['label' => 'Request a New Country / Portal', 'url' => '/contact'],
                ],
                'sort_order' => 2,
            ]);
            FooterSection::create([
                'title' => 'Company & Legal',
                'links' => [
                    ['label' => 'Contact', 'url' => '/contact'],
                    ['label' => 'Privacy Policy', 'url' => '/privacy'],
                    ['label' => 'Terms of Service', 'url' => '/terms'],
                ],
                'sort_order' => 3,
            ]);
        }
    }
}
