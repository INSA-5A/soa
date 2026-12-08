@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0lancer-services.ps1" %*
if errorlevel 1 pause
