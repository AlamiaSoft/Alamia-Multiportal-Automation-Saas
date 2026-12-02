<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\Identity;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\Identity\Pages\ManageStaffMembers;
use App\Models\TenantMembership;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Resources\Resource;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\IconColumn;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use Modules\PortalControl\Actions\RemoveTenantStaffAction;
use Modules\PortalControl\Actions\ToggleStaffMembershipStatusAction;
use Modules\PortalControl\Actions\UpsertTenantStaffAction;
use Modules\PortalControl\DTOs\TenantStaffInput;
use UnitEnum;

class StaffMemberResource extends Resource
{
    protected static ?string $model = TenantMembership::class;

    protected static ?string $tenantOwnershipRelationshipName = 'tenant';

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedUsers;

    protected static string|UnitEnum|null $navigationGroup = 'Identity & Staff';

    protected static ?string $navigationLabel = 'Staff Accounts';

    protected static ?string $slug = 'staff';

    protected static ?int $navigationSort = 1;

    public static function canViewAny(): bool
    {
        $user = auth()->user();
        $tenant = filament()->getTenant();

        return $user instanceof \App\Models\User
            && $tenant instanceof Tenant
            && $user->isTenantAdmin($tenant);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('id', 'asc')
            ->columns([
                TextColumn::make('user.name')->label('Staff Name')->searchable()->sortable(),
                TextColumn::make('user.email')->label('Login Email')->searchable()->sortable(),
                TextColumn::make('role')
                    ->label('Role')
                    ->state(fn (TenantMembership $record): string => $record->getRole() ?: 'operator')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'admin' ? 'warning' : 'info'),
                IconColumn::make('is_owner')->label('Owner')->boolean(),
                TextColumn::make('status')
                    ->label('Login Access')
                    ->formatStateUsing(fn (string $state): string => $state === 'active' ? 'Login Active' : 'Login Disabled')
                    ->badge()
                    ->color(fn (string $state): string => $state === 'active' ? 'success' : 'danger'),
                TextColumn::make('joined_at')->dateTime()->placeholder('—')->sortable(),
            ])
            ->recordActions([
                Action::make('editStaff')
                    ->label('Edit')
                    ->icon('heroicon-o-pencil-square')
                    ->fillForm(fn (TenantMembership $record): array => [
                        'name' => $record->user?->name ?? '',
                        'email' => $record->user?->email ?? '',
                        'role' => $record->getRole() ?: 'operator',
                        'status' => $record->status,
                    ])
                    ->form([
                        TextInput::make('name')->required()->maxLength(255),
                        TextInput::make('email')->email()->disabled()->dehydrated(true),
                        TextInput::make('password')
                            ->label('New Password (leave blank to keep current)')
                            ->password()
                            ->revealable()
                            ->minLength(6),
                        Select::make('role')
                            ->options([
                                'admin' => 'Agency Admin',
                                'operator' => 'Booking Operator',
                            ])
                            ->required(),
                        Select::make('status')
                            ->options([
                                'active' => 'Active',
                                'suspended' => 'Suspended',
                            ])
                            ->required(),
                    ])
                    ->action(function (TenantMembership $record, array $data): void {
                        $tenant = filament()->getTenant();
                        if (! $tenant instanceof Tenant) {
                            return;
                        }
                        app(UpsertTenantStaffAction::class)->execute(
                            $tenant,
                            new TenantStaffInput(
                                tenantId: $tenant->id,
                                name: (string) $data['name'],
                                email: (string) ($record->user?->email ?? $data['email']),
                                password: $data['password'] ?? null,
                                role: (string) $data['role'],
                                status: (string) $data['status'],
                                isOwner: (bool) $record->is_owner,
                                invitedByUserId: auth()->id(),
                            )
                        );
                        Notification::make()->title('Staff account updated')->success()->send();
                    }),
                Action::make('toggleStatus')
                    ->label(fn (TenantMembership $record): string => $record->status === 'active' ? 'Disable Login' : 'Enable Login')
                    ->icon(fn (TenantMembership $record): string => $record->status === 'active' ? 'heroicon-o-lock-closed' : 'heroicon-o-lock-open')
                    ->color(fn (TenantMembership $record): string => $record->status === 'active' ? 'danger' : 'success')
                    ->hidden(fn (TenantMembership $record): bool => (bool) $record->is_owner)
                    ->requiresConfirmation()
                    ->modalDescription(fn (TenantMembership $record): string => $record->status === 'active'
                        ? 'Disables both web portal login and Operator Console login for this staff member and logs out any active console sessions.'
                        : 'Re-enables web portal and Operator Console login for this staff member.')
                    ->action(function (TenantMembership $record): void {
                        $updated = app(ToggleStaffMembershipStatusAction::class)->execute($record);
                        Notification::make()
                            ->title($updated->status === 'active' ? 'Staff login enabled' : 'Staff login disabled & consoles logged out')
                            ->success()
                            ->send();
                    }),
                Action::make('removeStaff')
                    ->label('Remove')
                    ->color('danger')
                    ->hidden(fn (TenantMembership $record): bool => (bool) $record->is_owner)
                    ->requiresConfirmation()
                    ->action(function (TenantMembership $record): void {
                        $tenant = filament()->getTenant();
                        if ($tenant instanceof Tenant) {
                            app(RemoveTenantStaffAction::class)->execute($tenant, $record);
                            Notification::make()->title('Staff member removed from agency')->success()->send();
                        }
                    }),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageStaffMembers::route('/'),
        ];
    }
}
