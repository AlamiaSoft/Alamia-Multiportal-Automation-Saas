<?php

namespace App\Filament\Resources\Tenants\Tables;

use Alamia\Core\Tenant\Models\Tenant;
use Filament\Actions\Action;
use Filament\Actions\BulkActionGroup;
use Filament\Actions\DeleteBulkAction;
use Filament\Forms\Components\DateTimePicker;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use Modules\PortalControl\Actions\RestoreTenantLicenseAction;
use Modules\PortalControl\Actions\RevokeTenantLicenseAction;

class TenantsTable
{
    public static function configure(Table $table): Table
    {
        return $table
            ->columns([
                TextColumn::make('id')->label('Tenant ID')->searchable()->sortable(),
                TextColumn::make('name')->label('Agency')->searchable()->sortable(),
                TextColumn::make('email')->searchable(),
                TextColumn::make('plan')->badge()->placeholder('—'),
                TextColumn::make('license_state')
                    ->label('License Status')
                    ->state(fn (Tenant $record): string => $record->licenseStateLabel())
                    ->badge()
                    ->color(fn (Tenant $record): string => match (true) {
                        $record->hasValidLicense() => 'success',
                        $record->licenseViolation()['error_code'] === 'LICENSE_EXPIRED' => 'warning',
                        default => 'danger',
                    }),
                TextColumn::make('subscription_ends_at')->label('Subscription Ends')->dateTime()->placeholder('No Expiry')->sortable(),
                TextColumn::make('created_at')->dateTime()->sortable(),
            ])
            ->filters([
                SelectFilter::make('status')->options([
                    'active' => 'Active',
                    'trial' => 'Trial',
                    'suspended' => 'Suspended',
                    'cancelled' => 'Cancelled',
                ]),
            ])
            ->recordActions([
                Action::make('revokeLicense')
                    ->label('Revoke License')
                    ->icon('heroicon-o-shield-exclamation')
                    ->color('danger')
                    ->visible(fn (Tenant $record): bool => $record->hasValidLicense())
                    ->requiresConfirmation()
                    ->modalHeading('Revoke Agency Commercial License')
                    ->modalDescription('Suspends/cancels the entire agency license (non-payment, policy hold, or cancellation). Every Operator Console for this agency will stop and reject new logins until restored.')
                    ->form([
                        Select::make('status')
                            ->label('License Action')
                            ->options([
                                'suspended' => 'Suspend License (Non-Payment / Hold)',
                                'cancelled' => 'Cancel License (Terminated)',
                            ])
                            ->default('suspended')
                            ->required(),
                        TextInput::make('reason')
                            ->label('Reason')
                            ->placeholder('Non-payment invoice overdue / Contract ended')
                            ->maxLength(200),
                    ])
                    ->action(function (Tenant $record, array $data): void {
                        app(RevokeTenantLicenseAction::class)->execute(
                            $record,
                            (string) $data['status'],
                            $data['reason'] ?? null,
                        );
                        Notification::make()->title("Agency license updated to {$data['status']}")->warning()->send();
                    }),
                Action::make('restoreLicense')
                    ->label('Restore License')
                    ->icon('heroicon-o-check-badge')
                    ->color('success')
                    ->visible(fn (Tenant $record): bool => ! $record->hasValidLicense())
                    ->requiresConfirmation()
                    ->modalHeading('Restore / Renew Agency License')
                    ->form([
                        DateTimePicker::make('subscription_ends_at')
                            ->label('Subscription Ends At (optional renewal date)'),
                    ])
                    ->action(function (Tenant $record, array $data): void {
                        $endsAt = ! empty($data['subscription_ends_at'])
                            ? \Illuminate\Support\Carbon::parse($data['subscription_ends_at'])
                            : null;
                        app(RestoreTenantLicenseAction::class)->execute($record, $endsAt);
                        Notification::make()->title('Agency license restored')->success()->send();
                    }),
            ])
            ->toolbarActions([
                BulkActionGroup::make([
                    DeleteBulkAction::make(),
                ]),
            ]);
    }
}
