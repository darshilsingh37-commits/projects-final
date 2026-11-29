@echo off
title Camera Final - PC Viewer
start /min "" python "%~dp0PC_Viewer\server.py"
timeout /t 1 /nobreak >nul
where msedge >nul 2>&1
if %errorlevel%==0 (
    start "" msedge --app=http://127.0.0.1:9090
    exit /b
)
start "" http://127.0.0.1:9090
