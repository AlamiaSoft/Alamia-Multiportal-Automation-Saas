@echo off
title Alamia Operator Console
echo Starting Alamia Operator Console on http://127.0.0.1:8088 ...
start "" http://127.0.0.1:8088
f:\Playgrounds\bookingbot\ttttt\venv\Scripts\python.exe "%~dp0src\alamia_automation\web\server.py"
pause
