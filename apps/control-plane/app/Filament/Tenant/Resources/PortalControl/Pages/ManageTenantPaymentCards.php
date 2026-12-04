<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl\Pages;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\PortalControl\TenantPaymentCardResource;
use Filament\Actions\Action;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ManageRecords;
use Modules\OtpGateway\Models\PaymentCard;
use Modules\OtpGateway\Services\OtpIngestionService;

class ManageTenantPaymentCards extends ManageRecords
{
    protected static string $resource = TenantPaymentCardResource::class;

    protected function getHeaderActions(): array
    {
        return [
            Action::make('addCard')
                ->label('Register Payment Card')
                ->icon('heroicon-o-credit-card')
                ->form([
                    TextInput::make('label')
                        ->label('Card Label')
                        ->placeholder('e.g. Corporate Visa 1')
                        ->required()
                        ->maxLength(80),
                    TextInput::make('card_number')
                        ->label('Card Number (for Auto-Pay, stored encrypted)')
                        ->password()
                        ->revealable()
                        ->maxLength(24)
                        ->helperText('Optional if using manual checkout. Automatically derives Last 4 Digits.'),
                    TextInput::make('card_last4')
                        ->label('Last 4 Digits (if not entering full card number)')
                        ->placeholder('7390')
                        ->regex('/^\d{4}$/')
                        ->maxLength(4),
                    TextInput::make('cardholder_name')
                        ->label('Cardholder Name')
                        ->maxLength(120),
                    TextInput::make('expiry_month')
                        ->label('Expiry Month (MM)')
                        ->placeholder('08')
                        ->maxLength(2),
                    TextInput::make('expiry_year')
                        ->label('Expiry Year (YYYY)')
                        ->placeholder('2029')
                        ->maxLength(4),
                    TextInput::make('cvv')
                        ->label('CVV')
                        ->password()
                        ->revealable()
                        ->maxLength(4),
                    TextInput::make('registered_phone')
                        ->label('Registered SMS Phone (E.164)')
                        ->placeholder('+923001111111')
                        ->required()
                        ->maxLength(64)
                        ->helperText('Phone number on the Android SMS Forwarder receiving 3DS OTPs for this card.'),
                    TextInput::make('bank_name')
                        ->label('Bank / Issuer (Optional)')
                        ->maxLength(80),
                    Toggle::make('auto_pay_enabled')
                        ->label('Authorize for Automated Payments')
                        ->default(false)
                        ->helperText('Requires full card number, expiry, and CVV.'),
                    TextInput::make('authorized_routes_csv')
                        ->label('Authorized Routes (comma-separated, blank = all routes)')
                        ->placeholder('vfs-pk-jp, vfs-pk-at')
                        ->maxLength(255),
                    TextInput::make('notes')
                        ->label('Notes')
                        ->maxLength(255),
                ])
                ->action(function (array $data): void {
                    $tenant = filament()->getTenant();
                    if (! $tenant instanceof Tenant) {
                        return;
                    }

                    $cleanPan = preg_replace('/\D+/', '', (string) ($data['card_number'] ?? '')) ?? '';
                    $last4 = strlen($cleanPan) >= 12
                        ? substr($cleanPan, -4)
                        : (preg_replace('/\D+/', '', (string) ($data['card_last4'] ?? '')) ?? '');

                    if (strlen($last4) !== 4) {
                        Notification::make()->title('Enter either a valid card number or 4-digit last4.')->danger()->send();

                        return;
                    }

                    $normPhone = OtpIngestionService::normalizeRecipient((string) $data['registered_phone']);
                    $exists = PaymentCard::query()
                        ->where('tenant_id', $tenant->id)
                        ->where('card_last4', $last4)
                        ->where('registered_phone', $normPhone)
                        ->exists();

                    if ($exists) {
                        Notification::make()->title('This card and phone pair is already registered.')->danger()->send();

                        return;
                    }

                    PaymentCard::create([
                        'tenant_id' => $tenant->id,
                        'label' => trim((string) $data['label']),
                        'card_last4' => $last4,
                        'registered_phone' => $normPhone,
                        'bank_name' => filled($data['bank_name'] ?? null) ? trim((string) $data['bank_name']) : null,
                        'cardholder_name' => filled($data['cardholder_name'] ?? null) ? trim((string) $data['cardholder_name']) : null,
                        'card_number_encrypted' => $cleanPan !== '' ? $cleanPan : null,
                        'expiry_month_encrypted' => filled($data['expiry_month'] ?? null)
                            ? str_pad(preg_replace('/\D+/', '', (string) $data['expiry_month']) ?? '', 2, '0', STR_PAD_LEFT)
                            : null,
                        'expiry_year_encrypted' => filled($data['expiry_year'] ?? null)
                            ? (preg_replace('/\D+/', '', (string) $data['expiry_year']) ?? '')
                            : null,
                        'cvv_encrypted' => filled($data['cvv'] ?? null)
                            ? (preg_replace('/\D+/', '', (string) $data['cvv']) ?? '')
                            : null,
                        'is_active' => true,
                        'auto_pay_enabled' => (bool) ($data['auto_pay_enabled'] ?? false),
                        'authorized_routes' => TenantPaymentCardResource::parseRoutesInput($data['authorized_routes_csv'] ?? null),
                        'notes' => filled($data['notes'] ?? null) ? trim((string) $data['notes']) : null,
                    ]);

                    Notification::make()->title('Payment card registered')->success()->send();
                }),
        ];
    }
}
