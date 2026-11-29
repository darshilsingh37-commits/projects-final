@echo off
setlocal enabledelayedexpansion

:: Automatically find the folder where this batch script is running
set "ScriptDir=%~dp0"
set "OutputFile=%ScriptDir%Formatted_BrowserHistory.txt"

echo ===================================================
echo   PORTABLE BROWSER HISTORY EXPORTER (BULLET FORMAT)
echo ===================================================
echo Saving output directly to your USB drive...
echo. > "%OutputFile%"

:: Check if sqlite3.exe exists right next to the script
if not exist "%ScriptDir%sqlite3.exe" (
    echo [ERROR] sqlite3.exe was not found in this folder.
    echo Please make sure sqlite3.exe is in the exact same folder as this script.
    echo.
    pause
    exit /b
)

:: --- PROCESS GOOGLE CHROME ---
set "ChromeHistory=%LocalAppData%\Google\Chrome\User Data\Default\History"
if exist "%ChromeHistory%" (
    echo Processing Google Chrome...
    copy /y "%ChromeHistory%" "%temp%\ch_hist" >nul
    echo Chrome Browsing History: >> "%OutputFile%"
    
    :: Uses SQLite string concatenation to inject custom markdown bold markers and bullet points directly into the output rows
    "%ScriptDir%sqlite3.exe" "%temp%\ch_hist" "SELECT '* **' || datetime(last_visit_time/1000000-11644473600,'unixepoch','localtime') || '** | ' || url FROM urls ORDER BY last_visit_time DESC LIMIT 500;" >> "%OutputFile%"
)

:: --- PROCESS MICROSOFT EDGE ---
set "EdgeHistory=%LocalAppData%\Microsoft\Edge\User Data\Default\History"
if exist "%EdgeHistory%" (
    echo. >> "%OutputFile%"
    echo Processing Microsoft Edge...
    copy /y "%EdgeHistory%" "%temp%\edge_hist" >nul
    echo Edge Browsing History: >> "%OutputFile%"
    
    "%ScriptDir%sqlite3.exe" "%temp%\edge_hist" "SELECT '* **' || datetime(last_visit_time/1000000-11644473600,'unixepoch','localtime') || '** | ' || url FROM urls ORDER BY last_visit_time DESC LIMIT 500;" >> "%OutputFile%"
)

:: --- CLEAN UP TEMP COPIES ON THE HOST COMPUTER ---
del /q "%temp%\ch_hist" 2>nul
del /q "%temp%\edge_hist" 2>nul

echo.
echo ===================================================
echo   DONE! View data inside:
echo   %OutputFile%
echo ===================================================
pause
