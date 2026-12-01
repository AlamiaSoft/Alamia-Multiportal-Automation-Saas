<?php

namespace App\Filament\Resources\PortalControl;

use App\Filament\Resources\PortalControl\Pages\ManageCountryPlaybooks;
use App\PortalControl\Models\CountryPlaybook;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Actions\EditAction;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Resources\Resource;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use UnitEnum;

class CountryPlaybookResource extends Resource
{
    protected static ?string $model = CountryPlaybook::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedBookOpen;

    protected static string|UnitEnum|null $navigationGroup = 'Portal Control';

    protected static ?string $navigationLabel = 'Country Playbooks';

    protected static ?int $navigationSort = 4;

    public static function form(Schema $schema): Schema
    {
        return $schema->components([
            TextInput::make('route_code')->disabled(),
            TextInput::make('title')->required(),
            Select::make('rollout_status')
                ->options([
                    'LIVE' => 'LIVE (Ready for Agencies)',
                    'PILOT' => 'PILOT (Internal Testing)',
                    'COMING_SOON' => 'COMING_SOON',
                ])
                ->required(),
        ]);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('route_code')
            ->columns([
                TextColumn::make('route_code')->badge()->color('info')->searchable()->sortable(),
                TextColumn::make('title')->searchable(),
                TextColumn::make('rollout_status')
                    ->badge()
                    ->color(fn (string $state): string => match ($state) {
                        'LIVE' => 'success',
                        'PILOT' => 'warning',
                        default => 'gray',
                    }),
                TextColumn::make('bookable_summary')
                    ->label('Bookable Paths')
                    ->state(fn (CountryPlaybook $r): string => count($r->bookablePaths()).' / '.$r->totalPathsCount()),
                TextColumn::make('synced_at')->dateTime()->sortable(),
            ])
            ->recordActions([
                Action::make('viewLive')
                    ->label('Open Playbook')
                    ->url(fn (CountryPlaybook $r): string => route('playbooks.show', $r->route_code), shouldOpenInNewTab: true),
                EditAction::make(),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageCountryPlaybooks::route('/'),
        ];
    }
}
