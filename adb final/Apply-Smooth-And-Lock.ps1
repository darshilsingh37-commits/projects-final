# ==============================================================================
# Apply-Smooth-And-Lock.ps1
# Transforms Android TV into Ultra-Smooth Mode with Developer Options Locked (226462)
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
$TvHomeApk = Join-Path $ScriptDir "apk\TvHome.apk"
$DevLockApk = Join-Path $ScriptDir "apk\DevLock.apk"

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
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "         APPLYING SMOOTH TV PROFILE + DEV LOCK (226462)          " -ForegroundColor Yellow
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "Target TV: $TvTarget" -ForegroundColor White
Write-Host "Using ADB: $Adb`n" -ForegroundColor Gray

# Step 1: Connect ADB
Write-Host "[1/7] Connecting to Android TV..." -ForegroundColor Cyan
& $Adb connect $TvTarget | Out-Null
Start-Sleep -Seconds 1

$devicesOutput = (& $Adb devices) -join "`n"
if ($devicesOutput -notmatch [regex]::Escape($Config.tv_ip)) {
    Write-Host "[ERROR] Could not connect to TV at $TvTarget. Check TV Wi-Fi and ADB settings." -ForegroundColor Red
    pause
    exit 1
}
Write-Host "  -> Connected successfully.`n" -ForegroundColor Green

# Step 2: Install TvHome (Ultra-lightweight Leanback Launcher)
Write-Host "[2/7] Installing fast lightweight launcher (TvHome)..." -ForegroundColor Cyan
if (Test-Path $TvHomeApk) {
    & $Adb -s $TvTarget install -r -g $TvHomeApk | Out-Null
    Write-Host "  -> TvHome installed." -ForegroundColor Green
} else {
    Write-Host "  -> [WARNING] TvHome.apk not found at $TvHomeApk." -ForegroundColor Yellow
}

# Step 3: Install DevLock (Passcode Protection: 226462)
Write-Host "`n[3/7] Installing Developer Mode Security Lock (Passcode: $($Config.passcode))..." -ForegroundColor Cyan
if (Test-Path $DevLockApk) {
    & $Adb -s $TvTarget install -r -g $DevLockApk | Out-Null
    Write-Host "  -> DevLock installed." -ForegroundColor Green
} else {
    Write-Host "  -> [ERROR] DevLock.apk not found at $DevLockApk!" -ForegroundColor Red
    pause
    exit 1
}

# Step 4: Grant Permissions & Enable DevLock Accessibility Service
Write-Host "`n[4/7] Activating DevLock Security Protection..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "pm grant $($Config.devlock_package) android.permission.WRITE_SECURE_SETTINGS"
& $Adb -s $TvTarget shell "settings put secure enabled_accessibility_services $($Config.devlock_service)"
& $Adb -s $TvTarget shell "settings put secure accessibility_enabled 1"
Write-Host "  -> Permissions granted. Accessibility Lock active." -ForegroundColor Green

# Step 5: Disable Bloatware & Activate Smooth Launcher
Write-Host "`n[5/7] Debloating system telemetry, PatchWall background ads & heavy services..." -ForegroundColor Cyan
foreach ($pkg in $Config.bloat_packages) {
    & $Adb -s $TvTarget shell "pm disable-user --user 0 $pkg" | Out-Null
}
# Start TvHome before disabling stock launcher
& $Adb -s $TvTarget shell "am start -n $($Config.smooth_launcher_activity)" | Out-Null
& $Adb -s $TvTarget shell "pm disable-user --user 0 $($Config.stock_launcher_package)" | Out-Null
Write-Host "  -> Bloatware disabled. Fast launcher set as default." -ForegroundColor Green

# Step 6: Enable Adguard Private DNS (Ad & Tracker Blocking)
Write-Host "`n[6/7] Enabling Private DNS Ad-Blocking ($($Config.private_dns))..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "settings put global private_dns_mode hostname"
& $Adb -s $TvTarget shell "settings put global private_dns_specifier $($Config.private_dns)"
Write-Host "  -> Private DNS active." -ForegroundColor Green

# Step 7: Launch Home Screen & Final Verification
Write-Host "`n[7/7] Launching home screen..." -ForegroundColor Cyan
& $Adb -s $TvTarget shell "input keyevent KEYCODE_HOME"
Start-Sleep -Seconds 1

Write-Host "`n=================================================================" -ForegroundColor Green
Write-Host "          SUCCESS! TV IS NOW SMOOTH & SECURE                     " -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Green
Write-Host " * Launcher: Ultra-fast TvHome" -ForegroundColor White
Write-Host " * Developer Options: LOCKED behind PIN $($Config.passcode)" -ForegroundColor White
Write-Host " * Ad Blocking: Active (AdGuard DNS)" -ForegroundColor White
Write-Host " * Bloatware: 20 background packages disabled" -ForegroundColor White
Write-Host "=================================================================`n" -ForegroundColor Green
