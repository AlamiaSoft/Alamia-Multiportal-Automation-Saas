<?php

declare(strict_types=1);

namespace App\Filament\Tenant\Resources\Identity\Pages;

use Alamia\Core\Tenant\Models\Tenant;
use App\Filament\Tenant\Resources\Identity\StaffMemberResource;
use Filament\Actions\Action;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ManageRecords;
use Modules\PortalControl\Actions\UpsertTenantStaffAction;
use Modules\PortalControl\DTOs\TenantStaffInput;

class ManageStaffMembers extends ManageRecords
{
    protected static string $resource = StaffMemberResource::class;

    protected function getHeaderActions(): array
    {
        return [
            Action::make('addStaff')
                ->label('Add Staff Member')
                ->icon('heroicon-o-user-plus')
                ->form([
                    TextInput::make('name')->label('Full Name')->required()->maxLength(255),
                    TextInput::make('email')->label('Work Email')->email()->required()->maxLength(255),
                    TextInput::make('password')
                        ->label('Initial Password')
                        ->password()
                        ->revealable()
                        ->required()
                        ->minLength(6),
                    Select::make('role')
                        ->options([
                            'operator' => 'Booking Operator (Operator Console)',
                            'admin' => 'Agency Admin (Manage Staff & Console)',
                        ])
                        ->default('operator')
                        ->required(),
                ])
                ->action(function (array $data): void {
                    $tenant = filament()->getTenant();
                    if (! $tenant instanceof Tenant) {
                        return;
                    }
                    try {
                        app(UpsertTenantStaffAction::class)->execute(
                            $tenant,
                            new TenantStaffInput(
                                tenantId: $tenant->id,
                                name: (string) $data['name'],
                                email: (string) $data['email'],
                                password: (string) $data['password'],
                                role: (string) $data['role'],
                                status: 'active',
                                isOwner: false,
                                invitedByUserId: auth()->id(),
                            )
                        );
                        Notification::make()->title('Staff account created & activated')->success()->send();
                    } catch (\DomainException $e) {
                        Notification::make()->title($e->getMessage())->danger()->send();
                    }
                }),
        ];
    }
}
