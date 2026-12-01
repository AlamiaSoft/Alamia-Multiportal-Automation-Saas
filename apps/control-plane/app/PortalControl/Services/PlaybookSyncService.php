<?php

namespace App\PortalControl\Services;

use App\PortalControl\Models\CountryPlaybook;
use Illuminate\Support\Facades\File;

class PlaybookSyncService
{
    private const CSV_HEADER = 'firstname,surname,dateofbirth,gender,nationality,passportnumber,passport_expiry,email,phone_prefix,phone_number,route_code,location_code,category_code,sub_category_code,date_from,date_to,priority';

    private const COUNTRY_TITLES = [
        'vfs-pk-jp' => 'Japan (VFS Global Pakistan)',
        'vfs-pk-nl' => 'Netherlands (VFS Global Pakistan)',
        'vfs-pk-hu' => 'Hungary, Estonia & Lithuania (VFS Global Pakistan)',
        'vfs-pk-at' => 'Austria (VFS Global Pakistan)',
        'gvc-pk-gr' => 'Greece (GVCW Pakistan)',
    ];

    public function syncFromDomains(?string $domainsPath = null): array
    {
        $root = rtrim($domainsPath ?: (string) config('portal_control.domains_path'), '/\\');
        $routesGlob = $root.DIRECTORY_SEPARATOR.'visa-appointments'.DIRECTORY_SEPARATOR.'routes'.DIRECTORY_SEPARATOR.'*'.DIRECTORY_SEPARATOR.'route.json';
        $docsDir = $root.DIRECTORY_SEPARATOR.'visa-appointments'.DIRECTORY_SEPARATOR.'docs'.DIRECTORY_SEPARATOR.'country-workflows';

        $files = glob($routesGlob) ?: [];
        sort($files);
        $synced = [];

        foreach ($files as $routeFile) {
            $raw = json_decode((string) File::get($routeFile), true);
            if (! is_array($raw) || empty($raw['route_code'])) {
                continue;
            }

            $routeCode = (string) $raw['route_code'];
            $folderName = basename(dirname($routeFile));
            $rc = is_array($raw['route_config'] ?? null) ? $raw['route_config'] : [];

            $mdFile = $docsDir.DIRECTORY_SEPARATOR.$folderName.'.md';
            $guideMd = File::exists($mdFile) ? (string) File::get($mdFile) : '';

            $paths = is_array($rc['appointment_paths'] ?? null) ? $rc['appointment_paths'] : [];
            $catalog = is_array($rc['catalog'] ?? null) ? $rc['catalog'] : [];

            $existing = CountryPlaybook::where('route_code', $routeCode)->first();
            $defaultStatus = $routeCode === 'vfs-pk-jp' ? 'LIVE' : 'PILOT';

            $playbook = CountryPlaybook::updateOrCreate(
                ['route_code' => $routeCode],
                [
                    'domain_id' => (string) ($raw['domain_id'] ?? 'visa-appointments'),
                    'provider_code' => (string) ($raw['provider_code'] ?? 'vfs'),
                    'title' => self::COUNTRY_TITLES[$routeCode] ?? strtoupper($routeCode),
                    'origin_region' => (string) ($raw['origin_region'] ?? ''),
                    'destination_region' => (string) ($raw['destination_region'] ?? ''),
                    'base_url' => (string) ($raw['base_url'] ?? ''),
                    'route_header' => strtolower((string) ($rc['route_header'] ?? '')),
                    'rollout_status' => $existing?->rollout_status ?? $defaultStatus,
                    'workflow_version' => (string) ($rc['workflow_version'] ?? '1.0.0'),
                    'catalog_json' => $catalog,
                    'appointment_paths_json' => $paths,
                    'verification_policy_json' => is_array($rc['verification_policy'] ?? null) ? $rc['verification_policy'] : [],
                    'workflow_steps_json' => is_array($rc['workflow_steps'] ?? null) ? $rc['workflow_steps'] : [],
                    'operator_guide_md' => $guideMd,
                    'sample_csv' => $this->buildSampleCsv($routeCode, $paths, $catalog),
                    'synced_at' => now(),
                ]
            );

            $synced[] = $playbook->route_code;
        }

        return $synced;
    }

    private function buildSampleCsv(string $routeCode, array $paths, array $catalog): string
    {
        $rows = [self::CSV_HEADER];

        $bookable = array_values(array_filter($paths, fn (array $p): bool => (bool) ($p['bookable'] ?? false)));
        $candidates = ! empty($bookable) ? array_slice($bookable, 0, 2) : array_slice($paths, 0, 1);

        if (! empty($candidates)) {
            $idx = 1;
            foreach ($candidates as $path) {
                $center = (string) ($path['center_code'] ?? '');
                $cat = (string) ($path['appointment_type_code'] ?? '');
                $sub = (string) ($path['sub_type_code'] ?? '');
                $rows[] = sprintf(
                    'SAMPLE%d,APPLICANT,1992-05-14,M,PK,AB123456%d,2032-05-14,applicant%d@example.test,+92,300123456%d,%s,%s,%s,%s,2026-12-01,2026-12-31,%d',
                    $idx,
                    $idx,
                    $idx,
                    $idx,
                    $routeCode,
                    $center,
                    $cat,
                    $sub,
                    $idx * 10
                );
                $idx++;
            }
        } elseif (! empty($catalog['centers'][0])) {
            $c = $catalog['centers'][0];
            $cat = $c['categories'][0]['code'] ?? '';
            $sub = $c['categories'][0]['subcategories'][0]['code'] ?? '';
            $rows[] = sprintf(
                'SAMPLE1,APPLICANT,1992-05-14,M,PK,AB1234561,2032-05-14,applicant1@example.test,+92,3001234561,%s,%s,%s,%s,2026-12-01,2026-12-31,10',
                $routeCode,
                (string) ($c['code'] ?? ''),
                (string) $cat,
                (string) $sub
            );
        }

        return implode("\n", $rows)."\n";
    }
}
