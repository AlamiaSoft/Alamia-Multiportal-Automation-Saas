<?php

use App\PortalControl\Http\Controllers\PlaybookWebController;
use Illuminate\Support\Facades\Route;

require __DIR__.'/marketing.php';
require __DIR__.'/auth.php';

Route::get('/playbooks', [PlaybookWebController::class, 'index'])->name('playbooks.index');
Route::get('/playbooks/{routeCode}', [PlaybookWebController::class, 'show'])->name('playbooks.show');
