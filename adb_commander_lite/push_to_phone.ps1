$ErrorActionPreference = "Continue"
Write-Host "Waiting for device..."
adb wait-for-device

Write-Host "Device detected! Pushing adb_commander_lite to /sdcard/..."
adb shell "rm -rf /sdcard/adb_commander_lite"
adb push "C:\Users\darsh\Downloads\adb_commander_lite" /sdcard/adb_commander_lite

Write-Host "Setting up in Termux..."
adb shell "run-as com.termux rm -rf /data/data/com.termux/files/home/adb_commander_lite"
adb shell "run-as com.termux cp -r /sdcard/adb_commander_lite /data/data/com.termux/files/home/"
adb shell "run-as com.termux chmod +x /data/data/com.termux/files/home/adb_commander_lite/adb_commander.py"
adb shell "run-as com.termux chmod +x /data/data/com.termux/files/home/adb_commander_lite/start.sh"

adb shell "run-as com.termux sh -c 'printf \"#!/data/data/com.termux/files/usr/bin/bash\ncd /data/data/com.termux/files/home/adb_commander_lite\nexec python3 adb_commander.py \"`\"`$@\"`\"\n\" > /data/data/com.termux/files/usr/bin/start'"
adb shell "run-as com.termux chmod +x /data/data/com.termux/files/usr/bin/start"

adb shell "run-as com.termux sh -c 'printf \"#!/data/data/com.termux/files/usr/bin/bash\ncd /data/data/com.termux/files/home/adb_commander_lite\nexec python3 adb_commander.py \"`\"`$@\"`\"\n\" > /data/data/com.termux/files/usr/bin/darshil'"
adb shell "run-as com.termux chmod +x /data/data/com.termux/files/usr/bin/darshil"

Write-Host "DEPLOYMENT COMPLETE!"
