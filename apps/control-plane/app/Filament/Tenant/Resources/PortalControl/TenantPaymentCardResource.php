<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\PortalControl;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\PortalControl\Pages\ManageTenantPaymentCards;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Notifications\Notification;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\IconColumn;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use Modules\OtpGateway\Models\PaymentCard;
use Modules\OtpGateway\Services\OtpIngestionService;
use UnitEnum;

class TenantPaymentCardResource extends Resource
{
    protected static ?string $model = PaymentCard::class;

    protected static ?string $tenantOwnershipRelationshipName = 'tenant';

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedCreditCard;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Operations';

    protected static ?string $navigationLabel = 'Payment Cards & Phones';

    protected static ?string $modelLabel = 'Payment Card';

    protected static ?string $pluralModelLabel = 'Payment Cards & Phones';

    protected static ?string $slug = 'payment-cards';

    protected static ?int $navigationSort = 4;

    public static function canCreate(): bool
    {
        return false;
    }

    public static function canViewAny(): bool
    {
        $user = auth()->user();
        $tenant = filament()->getTenant();

        return $user instanceof \App\Models\User
            && $tenant instanceof Tenant
            && $user->isTenantAdmin($tenant);
    }

    public static function webhookUrlFor(PaymentCard $record): string
    {
        return url('/api/v1/webhooks/otp/inbound').'?'.http_build_query([
            'tenant_id' => $record->tenant_id,
            'recipient' => $record->registered_phone,
        ]);
    }

    /**
     * @return array<int, string>|null
     */
    public static function parseRoutesInput(?string $raw): ?array
    {
        if ($raw === null || trim($raw) === '') {
            return null;
        }

        $items = array_values(array_unique(array_filter(array_map(
            static fn (string $part): string => strtolower(trim($part)),
            explode(',', $raw)
        ))));

        return $items === [] ? null : $items;
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('id', 'desc')
            ->columns([
                TextColumn::make('label')->label('Card Label')->searchable()->sortable(),
                TextColumn::make('card_last4')
                    ->label('Card Ending')
                    ->formatStateUsing(fn (string $state): string => '••••'.$state)
                    ->badge()
                    ->color('info')
                    ->fontFamily('mono')
                    ->searchable(),
                TextColumn::make('registered_phone')
                    ->label('Registered SMS Phone')
                    ->copyable()
                    ->fontFamily('mono')
                    ->searchable(),
                TextColumn::make('bank_name')
                    ->label('Bank / Issuer')
                    ->placeholder('—')
                    ->searchable(),
                TextColumn::make('auto_pay_status')
                    ->label('Auto-Pay')
                    ->state(fn (PaymentCard $record): string => ($record->auto_pay_enabled && $record->hasCompleteCredentials()) ? 'Authorized' : 'Manual Only')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'Authorized' ? 'success' : 'gray'),
                IconColumn::make('is_active')->label('Active')->boolean()->sortable(),
                TextColumn::make('webhook_url')
                    ->label('Android SMS Webhook URL')
                    ->state(fn (PaymentCard $record): string => self::webhookUrlFor($record))
                    ->limit(42)
                    ->copyable()
                    ->copyMessage('Phone-specific webhook URL copied')
                    ->fontFamily('mono'),
            ])
            ->recordActions([
                Action::make('editCard')
                    ->label('Edit')
                    ->icon('heroicon-o-pencil-square')
                    ->fillForm(fn (PaymentCard $record): array => [
                        'label' => $record->label,
                        'card_last4' => $record->card_last4,
                        'registered_phone' => $record->registered_phone,
                        'bank_name' => $record->bank_name,
                        'cardholder_name' => $record->cardholder_name,
                        'auto_pay_enabled' => $record->auto_pay_enabled,
                        'authorized_routes_csv' => implode(', ', $record->authorized_routes ?? []),
                        'is_active' => $record->is_active,
                        'notes' => $record->notes,
                    ])
                    ->form([
                        TextInput::make('label')->label('Card Label')->required()->maxLength(80),
                        TextInput::make('card_number')
                            ->label('New Full Card Number (leave blank to keep existing)')
                            ->password()
                            ->revealable()
                            ->maxLength(24)
                            ->helperText('Stored encrypted. Leave blank to keep existing card number.'),
                        TextInput::make('card_last4')
                            ->label('Last 4 Digits')
                            ->required()
                            ->regex('/^\d{4}$/')
                            ->maxLength(4),
                        TextInput::make('cardholder_name')->label('Cardholder Name')->maxLength(120),
                        TextInput::make('expiry_month')
                            ->label('Expiry Month (MM — leave blank to keep existing)')
                            ->maxLength(2),
                        TextInput::make('expiry_year')
                            ->label('Expiry Year (YYYY — leave blank to keep existing)')
                            ->maxLength(4),
                        TextInput::make('cvv')
                            ->label('CVV (leave blank to keep existing)')
                            ->password()
                            ->revealable()
                            ->maxLength(4),
                        TextInput::make('registered_phone')
                            ->label('Registered SMS Phone (E.164)')
                            ->required()
                            ->maxLength(64)
                            ->helperText('Phone number on the Android SMS Forwarder receiving 3DS OTPs for this card (e.g. +923001111111).'),
                        TextInput::make('bank_name')->label('Bank / Issuer (Optional)')->maxLength(80),
                        Toggle::make('auto_pay_enabled')
                            ->label('Authorize for Automated Payments')
                            ->helperText('When enabled, Operator Consoles can fetch encrypted card details and submit 3DS OTPs automatically.'),
                        TextInput::make('authorized_routes_csv')
                            ->label('Authorized Routes (comma-separated, blank = all routes)')
                            ->placeholder('vfs-pk-jp, vfs-pk-at')
                            ->maxLength(255),
                        Toggle::make('is_active')->label('Active')->default(true),
                        TextInput::make('notes')->label('Notes')->maxLength(255),
                    ])
                    ->action(function (PaymentCard $record, array $data): void {
                        $tenant = filament()->getTenant();
                        if (! $tenant instanceof Tenant) {
                            return;
                        }

                        $cleanPan = preg_replace('/\D+/', '', (string) ($data['card_number'] ?? '')) ?? '';
                        $last4 = strlen($cleanPan) >= 12 ? substr($cleanPan, -4) : (string) $data['card_last4'];
                        $normPhone = OtpIngestionService::normalizeRecipient((string) $data['registered_phone']);

                        $exists = PaymentCard::query()
                            ->where('tenant_id', $tenant->id)
                            ->where('card_last4', $last4)
                            ->where('registered_phone', $normPhone)
                            ->whereKeyNot($record->id)
                            ->exists();

                        if ($exists) {
                            Notification::make()->title('This card and phone pair already exists.')->danger()->send();

                            return;
                        }

                        $updates = [
                            'label' => trim((string) $data['label']),
                            'card_last4' => $last4,
                            'registered_phone' => $normPhone,
                            'bank_name' => filled($data['bank_name'] ?? null) ? trim((string) $data['bank_name']) : null,
                            'cardholder_name' => filled($data['cardholder_name'] ?? null) ? trim((string) $data['cardholder_name']) : null,
                            'auto_pay_enabled' => (bool) ($data['auto_pay_enabled'] ?? false),
                            'authorized_routes' => self::parseRoutesInput($data['authorized_routes_csv'] ?? null),
                            'is_active' => (bool) ($data['is_active'] ?? true),
                            'notes' => filled($data['notes'] ?? null) ? trim((string) $data['notes']) : null,
                        ];

                        if ($cleanPan !== '') {
                            $updates['card_number_encrypted'] = $cleanPan;
                        }
                        if (filled($data['expiry_month'] ?? null)) {
                            $updates['expiry_month_encrypted'] = str_pad(preg_replace('/\D+/', '', (string) $data['expiry_month']) ?? '', 2, '0', STR_PAD_LEFT);
                        }
                        if (filled($data['expiry_year'] ?? null)) {
                            $updates['expiry_year_encrypted'] = preg_replace('/\D+/', '', (string) $data['expiry_year']) ?? '';
                        }
                        if (filled($data['cvv'] ?? null)) {
                            $updates['cvv_encrypted'] = preg_replace('/\D+/', '', (string) $data['cvv']) ?? '';
                        }

                        $record->update($updates);

                        Notification::make()->title('Payment card updated')->success()->send();
                    }),
                Action::make('deleteCard')
                    ->label('Remove')
                    ->icon('heroicon-o-trash')
                    ->color('danger')
                    ->requiresConfirmation()
                    ->action(function (PaymentCard $record): void {
                        $record->delete();
                        Notification::make()->title('Payment card removed')->success()->send();
                    }),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageTenantPaymentCards::route('/'),
        ];
    }
}
