@echo off
title Apply Smooth TV Profile + Dev Lock (226462)
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Apply-Smooth-And-Lock.ps1"
echo.
echo Press any key to exit...
pause >nul
