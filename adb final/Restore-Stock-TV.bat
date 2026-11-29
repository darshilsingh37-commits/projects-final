@echo off
title Restore Stock Android TV
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Restore-Stock-TV.ps1"
echo.
echo Press any key to exit...
pause >nul
