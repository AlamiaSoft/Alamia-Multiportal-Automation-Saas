<?php

namespace App\Filament\Resources\PortalControl;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Resources\PortalControl\Pages\ListOtpMessages;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Infolists\Components\TextEntry;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use Illuminate\Database\Eloquent\Builder;
use Modules\OtpGateway\Models\OtpMessage;
use UnitEnum;

class OtpMessageResource extends Resource
{
    protected static ?string $model = OtpMessage::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedShieldCheck;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Control';

    protected static ?string $navigationLabel = 'Received OTPs';

    protected static ?string $modelLabel = 'Received OTP';

    protected static ?string $pluralModelLabel = 'Received OTPs';

    protected static ?string $slug = 'portal-control/otp-messages';

    protected static ?int $navigationSort = 4;

    public static function canCreate(): bool
    {
        return false;
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('received_at', 'desc')
            ->poll('5s')
            ->columns([
                TextColumn::make('tenant_id')->label('Agency')->searchable()->sortable(),
                TextColumn::make('channel')
                    ->label('Channel')
                    ->formatStateUsing(fn (string $state): string => $state === 'sms' ? 'Mobile (SMS)' : 'Email')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'sms' ? 'warning' : 'info')
                    ->sortable(),
                TextColumn::make('otp_purpose')
                    ->label('Purpose')
                    ->formatStateUsing(fn (?string $state): string => $state === 'payment_3ds' ? 'Card 3DS' : 'Portal Login')
                    ->badge()
                    ->color(fn (?string $state): string => $state === 'payment_3ds' ? 'warning' : 'gray')
                    ->sortable(),
                TextColumn::make('card_last4')
                    ->label('Card')
                    ->formatStateUsing(fn (?string $state): string => $state ? '••••'.$state : '—')
                    ->fontFamily('mono')
                    ->placeholder('—')
                    ->searchable(),
                TextColumn::make('recipient')
                    ->label('Recipient (Email / Mobile)')
                    ->searchable()
                    ->copyable(),
                TextColumn::make('sender')
                    ->label('Sender')
                    ->searchable()
                    ->limit(28)
                    ->placeholder('—'),
                TextColumn::make('detected_route_code')
                    ->label('Route')
                    ->badge()
                    ->color('info')
                    ->placeholder('Generic')
                    ->sortable(),
                TextColumn::make('masked_otp')
                    ->label('OTP Code')
                    ->state(fn (OtpMessage $record): string => $record->maskedOtp())
                    ->fontFamily('mono'),
                TextColumn::make('otp_state')
                    ->label('State')
                    ->state(fn (OtpMessage $record): string => $record->maskedStatus())
                    ->badge()
                    ->color(fn (string $state): string => match ($state) {
                        'AVAILABLE' => 'success',
                        'CONSUMED' => 'info',
                        default => 'gray',
                    }),
                TextColumn::make('received_at')->label('Received')->dateTime()->sortable(),
                TextColumn::make('expires_at')->label('Expires')->dateTime()->sortable(),
                TextColumn::make('consumed_at')->label('Consumed')->dateTime()->placeholder('—'),
            ])
            ->filters([
                SelectFilter::make('channel')
                    ->label('Channel')
                    ->options([
                        'email' => 'Email',
                        'sms' => 'Mobile (SMS)',
                    ]),
                SelectFilter::make('otp_purpose')
                    ->label('Purpose')
                    ->options([
                        'portal_login' => 'Portal Login',
                        'payment_3ds' => 'Card 3DS',
                    ]),
                SelectFilter::make('tenant_id')
                    ->label('Agency')
                    ->options(fn (): array => Tenant::query()->orderBy('name')->pluck('name', 'id')->all()),
                SelectFilter::make('detected_route_code')
                    ->label('Route')
                    ->options([
                        'vfs-pk-jp' => 'Japan (vfs-pk-jp)',
                        'vfs-pk-nl' => 'Netherlands (vfs-pk-nl)',
                        'vfs-pk-hu' => 'Hungary (vfs-pk-hu)',
                        'vfs-pk-at' => 'Austria (vfs-pk-at)',
                        'gvc-pk-gr' => 'Greece (gvc-pk-gr)',
                    ]),
                SelectFilter::make('otp_state')
                    ->label('State')
                    ->options([
                        'AVAILABLE' => 'Available',
                        'CONSUMED' => 'Consumed',
                        'EXPIRED' => 'Expired',
                    ])
                    ->query(function (Builder $query, array $data): Builder {
                        $value = $data['value'] ?? null;
                        if ($value === 'AVAILABLE') {
                            return $query->whereNull('consumed_at')->where('expires_at', '>', now());
                        }
                        if ($value === 'CONSUMED') {
                            return $query->whereNotNull('consumed_at');
                        }
                        if ($value === 'EXPIRED') {
                            return $query->whereNull('consumed_at')->where('expires_at', '<=', now());
                        }

                        return $query;
                    }),
            ])
            ->recordActions([
                Action::make('revealOtp')
                    ->label('Reveal OTP')
                    ->icon('heroicon-o-eye')
                    ->color('gray')
                    ->modalHeading('Received OTP Details')
                    ->modalSubmitAction(false)
                    ->modalCancelActionLabel('Close')
                    ->schema([
                        TextEntry::make('channel')
                            ->label('Channel')
                            ->state(fn (OtpMessage $record): string => $record->channel === 'sms' ? 'Mobile (SMS)' : 'Email')
                            ->badge(),
                        TextEntry::make('otp_purpose')
                            ->label('Purpose')
                            ->state(fn (OtpMessage $record): string => $record->otp_purpose === 'payment_3ds' ? 'Card 3DS' : 'Portal Login')
                            ->badge(),
                        TextEntry::make('card_last4')
                            ->label('Card Ending')
                            ->state(fn (OtpMessage $record): string => $record->card_last4 ? '••••'.$record->card_last4 : '—'),
                        TextEntry::make('recipient')
                            ->label('Recipient (Email / Mobile)')
                            ->copyable(),
                        TextEntry::make('plaintext_otp')
                            ->label('Decrypted OTP Code')
                            ->state(fn (OtpMessage $record): string => $record->safePlaintextOtp() ?? 'Unavailable')
                            ->copyable()
                            ->fontFamily('mono'),
                        TextEntry::make('sender')
                            ->label('Sender')
                            ->placeholder('—'),
                        TextEntry::make('subject')
                            ->label('Subject')
                            ->placeholder('—'),
                        TextEntry::make('detected_portal_url')
                            ->label('Detected Portal URL')
                            ->placeholder('—'),
                        TextEntry::make('consumed_by_lease_id')
                            ->label('Consumed By Lease ID')
                            ->placeholder('Not consumed')
                            ->copyable(),
                    ]),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ListOtpMessages::route('/'),
        ];
    }
}
