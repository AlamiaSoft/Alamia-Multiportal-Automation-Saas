<?php

declare(strict_types=1);

namespace Modules\OtpGateway\Models;

use Alamia\Core\Tenant\Models\Tenant;
use Illuminate\Database\Eloquent\Casts\Attribute;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Modules\OtpGateway\Services\OtpIngestionService;

class PaymentCard extends Model
{
    protected $table = 'portal_payment_cards';

    protected $fillable = [
        'tenant_id',
        'label',
        'card_last4',
        'registered_phone',
        'bank_name',
        'cardholder_name',
        'card_number_encrypted',
        'expiry_month_encrypted',
        'expiry_year_encrypted',
        'cvv_encrypted',
        'is_active',
        'auto_pay_enabled',
        'authorized_routes',
        'notes',
    ];

    protected $hidden = [
        'card_number_encrypted',
        'expiry_month_encrypted',
        'expiry_year_encrypted',
        'cvv_encrypted',
    ];

    protected $casts = [
        'card_number_encrypted' => 'encrypted',
        'expiry_month_encrypted' => 'encrypted',
        'expiry_year_encrypted' => 'encrypted',
        'cvv_encrypted' => 'encrypted',
        'is_active' => 'boolean',
        'auto_pay_enabled' => 'boolean',
        'authorized_routes' => 'array',
    ];

    protected function registeredPhone(): Attribute
    {
        return Attribute::make(
            set: fn (?string $value): string => OtpIngestionService::normalizeRecipient((string) $value),
        );
    }

    protected function cardLast4(): Attribute
    {
        return Attribute::make(
            set: fn (?string $value): string => substr(preg_replace('/\D+/', '', (string) $value) ?? '', -4),
        );
    }

    public function tenant(): BelongsTo
    {
        return $this->belongsTo(Tenant::class, 'tenant_id', 'id');
    }

    public function maskedCard(): string
    {
        return '••••'.$this->card_last4;
    }

    public function hasCompleteCredentials(): bool
    {
        return filled($this->card_number_encrypted)
            && filled($this->expiry_month_encrypted)
            && filled($this->expiry_year_encrypted)
            && filled($this->cvv_encrypted);
    }

    public function isAuthorizedForRoute(?string $routeCode): bool
    {
        if (! $this->is_active || ! $this->auto_pay_enabled || ! $this->hasCompleteCredentials()) {
            return false;
        }

        $routes = array_values(array_filter(array_map(
            static fn ($r): string => strtolower(trim((string) $r)),
            $this->authorized_routes ?? []
        )));

        if ($routes === [] || $routeCode === null || trim($routeCode) === '') {
            return true;
        }

        return in_array(strtolower(trim($routeCode)), $routes, true);
    }
}
