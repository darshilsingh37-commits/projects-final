@echo off
title Home CCTV Admin
start /min "" python "C:\Users\darsh\.gemini\antigravity\scratch\HomeCctvAdmin\server.py"
timeout /t 1 /nobreak >nul
where msedge >nul 2>&1
if %errorlevel%==0 (
    start "" msedge --app=http://127.0.0.1:9090
    exit /b
)
start "" http://127.0.0.1:9090
