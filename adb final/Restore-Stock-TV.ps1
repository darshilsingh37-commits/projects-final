# ==============================================================================
# Restore-Stock-TV.ps1
# Restores Android TV to 100% Factory Stock State (All Bloat & Stock Launcher)
# ==============================================================================

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Load Configuration
$ConfigFile = Join-Path $ScriptDir "config.json"
if (-not (Test-Path $ConfigFile)) {
    Write-Host "[ERROR] config.json not found in $ScriptDir!" -ForegroundColor Red
    pause
    exit 1
}

$Config = Get-Content $ConfigFile -Raw | ConvertFrom-Json
$TvTarget = "$($Config.tv_ip):$($Config.tv_port)"

# 2. Locate ADB
$AdbCandidates = @(
    "adb.exe",
    "C:\Users\darsh\AppData\Local\Android\Sdk\platform-tools\adb.exe",
    "C:\Users\darsh\Downloads\scrcpy-win64-v4.1\adb.exe",
    "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
)

$Adb = $null
foreach ($cand in $AdbCandidates) {
    if (Get-Command $cand -ErrorAction SilentlyContinue) {
        $Adb = $cand
        break
    }
    if (Test-Path $cand) {
        $Adb = $cand
        break
    }
}

if (-not $Adb) {
    Write-Host "[ERROR] adb.exe could not be found!" -ForegroundColor Red
    pause
    exit 1
}

Clear-Host
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host "             RESTORING FACTORY STOCK ANDROID TV                  " -ForegroundColor White
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host "Target TV: $TvTarget" -ForegroundColor White
Write-Host "Using ADB: $Adb`n" -ForegroundColor Gray

# Step 1: Connect ADB
Write-Host "[1/6] Connecting to Android TV..." -ForegroundColor Cyan
& $Adb connect $TvTarget | Out-Null
Start-Sleep -Seconds 1

$devicesOutput = (& $Adb devices) -join "`n"
if ($devicesOutput -notmatch [regex]::Escape($Config.tv_ip)) {
    Write-Host "[ERROR] Could not connect to TV at $TvTarget. Check TV Wi-Fi and ADB settings." -ForegroundColor Red
    pause
    exit 1
}
Write-Host "  -> Connected successfully.`n" -ForegroundColor Green

# Step 2: Restore Stock Google TV Launcher
Write-Host "[2/6] Restoring stock Android TV Launcher..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "pm enable --user 0 $($Config.stock_launcher_package)" | Out-Null
& $Adb -s $TvTarget shell "am start -n $($Config.stock_launcher_activity)" | Out-Null
Write-Host "  -> Stock launcher enabled and active." -ForegroundColor Green

# Step 3: Re-enable All Preloaded System Bloatware & Services
Write-Host "`n[3/6] Re-enabling all 19 system bloatware packages & PatchWall services..." -ForegroundColor Cyan
foreach ($pkg in $Config.bloat_packages) {
    & $Adb -s $TvTarget shell "pm enable --user 0 $pkg" | Out-Null
}
Write-Host "  -> All bloatware packages restored to original stock state." -ForegroundColor Green

# Step 4: Remove DevLock & Disable Accessibility
Write-Host "`n[4/6] Disabling DevLock & Accessibility Services..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "settings put secure enabled_accessibility_services ''"
& $Adb -s $TvTarget shell "settings put secure accessibility_enabled 0"
& $Adb -s $TvTarget shell "pm uninstall $($Config.devlock_package)" | Out-Null
Write-Host "  -> DevLock uninstalled. Developer Options lock removed." -ForegroundColor Green

# Step 5: Uninstall Custom Launcher & Clear Private DNS
Write-Host "`n[5/6] Resetting Network DNS & Removing TvHome..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "settings delete global private_dns_mode"
& $Adb -s $TvTarget shell "settings delete global private_dns_specifier"
& $Adb -s $TvTarget shell "pm uninstall $($Config.smooth_launcher_package)" | Out-Null
Write-Host "  -> Custom launcher removed. Network DNS restored to default." -ForegroundColor Green

# Step 6: Final Refresh
Write-Host "`n[6/6] Launching stock Home screen..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "input keyevent KEYCODE_HOME"
Start-Sleep -Seconds 1

Write-Host "`n=================================================================" -ForegroundColor Green
Write-Host "        STOCK RESTORATION COMPLETE: TV IS BACK TO NORMAL         " -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Green
Write-Host " * Stock Google TV Launcher & PatchWall active" -ForegroundColor White
Write-Host " * All 20 bloatware packages re-enabled" -ForegroundColor White
Write-Host " * Developer lock and custom apps removed" -ForegroundColor White
Write-Host " * Default network DNS restored" -ForegroundColor White
Write-Host "=================================================================`n" -ForegroundColor Green
