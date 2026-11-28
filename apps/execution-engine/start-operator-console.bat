@echo off
title Alamia Operator Console
echo Starting Alamia Operator Console on http://127.0.0.1:8088 ...
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8088"
python "%~dp0src\alamia_automation\web\server.py"
pause
