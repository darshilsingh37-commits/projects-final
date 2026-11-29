# ADB Final — Unified Surveillance, Audio & Control Suite for Android Phones, Tablets & TVs

A comprehensive, self-contained suite for remote control, live CCTV surveillance, audio effects, file management, and wireless TCP/IP management for Android devices (TVs, phones, and tablets).

---

## 📂 Folder Overview (`adb final`)

```text
adb final/
│
├── apk/                         # Ready-to-install Android Application Packages
│   ├── AdbCommander.apk         # Native Android Remote, CCTV Monitor, File Puller & Speaker Deck
│   ├── Deadshot.apk             # WebGL FPS Client (Deadshot.io) with Mouse Aiming & WASD
│   ├── DevLock.apk              # Passcode Gatekeeper for Dev Options (PIN: 226462)
│   └── TvHome.apk               # Ultra-smooth, ad-free lightweight TV launcher
│
├── sounds/                      # Pre-generated 44.1kHz audio assets for speaker triggers
│   ├── police_siren.wav         # Loud alternating warble siren
│   ├── loud_alarm.wav           # Piercing pulsing buzzer alarm
│   ├── beep_alert.wav           # Attention chime tone
│   └── sonar_ping.wav           # Deep sonar ping decay
│
├── wallpapers/                  # High-definition curated wallpapers
│   ├── aurora.jpg
│   ├── cyberpunk.jpg
│   ├── deep_space.jpg
│   └── minimal_dark.jpg
│
├── pulled_files/                # Destination directory for files & photos pulled from devices
│
├── adb_commander.py             # Command Prompt & Terminal CLI Tool (Python + ADB + Scrcpy + Gemini)
├── tv_deck.py                   # Desktop Graphical Control Deck (CustomTkinter GUI)
├── config.json                  # Device IP addresses, ports, security PIN, and packages
│
├── Launch-ADB-Commander.bat     # 1-Click launcher for Command Prompt CLI
├── Launch-TV-Commander.bat      # 1-Click launcher for Graphical GUI Deck
├── Apply-Smooth-And-Lock.bat    # 1-Click TV optimization & AdGuard Private DNS lock
├── Apply-Smooth-And-Lock.ps1    # PowerShell engine for Apply-Smooth-And-Lock
├── Restore-Stock-TV.bat         # 1-Click rollback to factory TV launcher & stock apps
├── Restore-Stock-TV.ps1         # PowerShell engine for Restore-Stock-TV
│
└── src/                         # Full source code and automated build scripts
    ├── adb_commander_src/       # Java source for AdbCommander app
    ├── deadshot_src/            # Java source for Deadshot FPS launcher
    ├── devlock_src/             # Java source for DevLock accessibility service
    ├── build_adb_commander.ps1  # Automated build script for AdbCommander
    ├── build_deadshot.ps1       # Automated build script for Deadshot
    └── debug.keystore           # Signing keystore
```

---

## 🚀 Key Features

### 1. 📹 Real-Time CCTV Surveillance & Camera Studio
- **Live Camera Streaming (Scrcpy 4.1):** Turn any Android phone directly into a high-definition 1080p CCTV camera streaming straight to your PC monitor.
- **Live Microphone Audio Forwarding:** Captures live audio directly from the device's microphone into your PC speakers (`--audio-source=mic`).
- **Stealth CCTV Mode:** Streams live camera video and microphone audio while keeping the phone's screen completely **OFF** (`--turn-screen-off`).
- **Live CCTV Recording:** Records camera surveillance directly into an `.mp4` video file in your Downloads folder.
- **Native Camera Control:** Launch native camera in Photo or Video mode, or trigger shutter snaps remotely (`input keyevent 27`).
- **Live Screen Video Recording:** Record 15s or 30s high-bitrate screen video and auto-pull to PC.

---

### 2. 🔊 Speaker Deck & Audio Effects
- **Volume Booster:** Instantly boosts device volume to **100% MAXIMUM** (index 15 on media and alarms via `cmd media_session`).
- **Preset Sound Triggers:**
  - 🚨 **Police Siren:** Loud alternating frequency warble siren.
  - ⏰ **Loud Alarm:** Piercing high-pitch pulsing buzzer.
  - 🔔 **Beep Alert:** Clean dual-tone chime.
  - 🔊 **Sonar Ping:** Deep decay submarine ping.
  - 🎵 **System Ringtone:** Triggers built-in device ringtones (`POCO.ogg` / `AlarmClock.ogg`).
  - 📁 **Custom Audio File:** Select any `.mp3` or `.wav` from your PC to push and blast through the device speaker.
- **Instant Stop:** 1-Click button to immediately kill audio playback and return to home screen.

---

### 3. 📁 File Explorer & 1-Click Photo Pull
- **📸 1-Click "Pull Latest Photo":** Automatically scans `/sdcard/DCIM/Camera/`, `/sdcard/Pictures/`, and `/sdcard/Download/` for the newest photo/video and downloads it directly to `adb final\pulled_files`.
- **Directory Browser:** Navigate `/sdcard/` directories with folder size, date, and name.
- **Pull Any File:** Select any file or directory and pull it to PC or between devices.
- **Push Files:** Send any file or APK from your PC directly to the target device.

---

### 4. 🌐 Super Router & Non-ADB Connected Device Manager
- **Zero-ADB Smart Device Controls (TVs, Phones, PCs, Consoles):**
  - **🚫 Real-Time Internet Cut / Block (DROP Firewall Rule):** Instantly cuts WAN internet access for any targeted device (by MAC / IP) in under 1 second using router UCI firewall rules. The device remains on Wi-Fi but has **zero** internet access. Other network users are 100% unaffected!
  - **✅ Instant Internet Restore:** 1-Click removal of firewall DROP rules, restoring instant full-speed internet access.
  - **⚡ Wake-on-LAN (WOL) Magic Packet:** Sends standard 102-byte UDP magic packets to ports 7 & 9 to wake Smart TVs, PCs, and consoles from sleep over Wi-Fi/Ethernet without ADB.
  - **📺 Smart TV DIAL Protocol Launcher:** Launches YouTube and casts videos onto Smart TV screens over HTTP port 8008 without requiring ADB or developer options enabled.
  - **🔍 Deep Port Scan & Service Fingerprinting:** Probes 15 essential ports (FTP, SSH, Telnet, DNS, HTTP, HTTPS, RTSP, SSDP, ADB, AirPlay, DIAL, etc.) to discover open services and quick-actions (e.g., connect ADB, launch browser, cast TV).
  - **📡 Live Latency & Packet Loss Monitor:** High-precision ICMP/TCP ping monitor.
  - **No-Password Local Wi-Fi Discovery:** Multi-threaded sweep and ARP analysis discovers all network clients without any router login.

- **Universal Super Router Management Engine:**
  - Full support for OpenWrt, UBUS JSON-RPC, Airtel Xstream Fiber, Nokia, GX Group, TP-Link, Sercomm, Jio, etc.
  - **Read & Change Wi-Fi Credentials:** Real-time reading and updating of 2.4 GHz & 5.0 GHz SSIDs and passwords.
  - **📻 Wi-Fi Radios ON/OFF:** Master toggle for 2.4 GHz and 5.0 GHz radios directly into `uci wireless`.
  - **⚡ 2-Minute WPS Push-Button:** Triggers hardware WPS PBC mode to pair Smart TVs, printers, or extenders without passwords.
  - **🔀 WAN Port Forwarding (DNAT / Virtual Server):** View, add, and delete external WAN port forwarding rules.
  - **📌 Static IP DHCP Reservations:** Bind MAC addresses to fixed IP addresses.
  - **📊 Live Router Telemetry:** Real-time CPU load average, RAM usage (total/used/free), and uptime monitoring.

---

### 5. 🌍 Controlling Devices Across Different Networks (Phone on 4G/5G, TV at Home, PC Elsewhere)
How to connect and control your TV and phone when they are on completely different networks:
1. **Method 1 (Recommended — Zero Port Forwarding): Tailscale Mesh VPN**
   - Install **Tailscale** on PC, phone, and Android TV (from Play Store or sideload APK).
   - Sign in to the same account on all three devices.
   - Each device receives a private 100.x.y.z IP that works encrypted anywhere globally across 4G/5G, hotspots, and office Wi-Fi.
   - Simply connect via `adb connect 100.x.y.z:5555` or enter the Tailscale IP in TV Commander / ADB Commander!
2. **Method 2: Cloud TCP Tunneling (Pinggy / Playit.gg / ngrok)**
   - Exposes port 5555 via a public TCP tunnel (e.g., `tcp.pinggy.io:XXXXX`).
   - Connect from anywhere: `adb connect tcp.pinggy.io:XXXXX`.
3. **Method 3: Router WAN Port Forwarding**
   - Use the built-in **WAN Port Forwarding** feature in the Super Router Manager to forward external WAN port (e.g. 55555) to TV internal IP `192.168.1.74:5555`.
   - Connect via `adb connect YOUR_PUBLIC_IP:55555`.

---

### 6. ⚡ Pro Real Developer Terminal (Android App)
- **High-Contrast Dark Theme:** Cyber-black terminal background (`#080b11`) with matrix green glowing text (`#00FF66`) in clean monospace font.
- **Dual Execution Mode:**
  - **Remote ADB Shell:** Dispatches commands wirelessly to the target device (TV or phone).
  - **Local Phone Shell:** Executes native Linux / Android commands directly on your phone using `/system/bin/sh` without needing any external tools.
- **Quick Command Chips (1-Click Run):**
  - `ls -la`, `top -n 1`, `ps -A`, `ip addr`, `getprop`, `df -h`, `pm list packages -3`, `dumpsys battery`, `uname -a`.
- **Command History:** `▲` (Prev) and `▼` (Next) buttons to cycle through your previous commands.
- **1-Click Clipboard Copy (`📋`):** Copies the entire terminal session output to the Android clipboard.

---

### 6. 🕶 Dual Stealth CCTV Surveillance Fix
- **Sensor Stealth Mode:** Directly captures the raw hardware camera sensor via Scrcpy 4.1 (`--video-source=camera`) while setting display brightness to 0 (`settings put system screen_brightness 0`). Does not trigger Scrcpy power mode crashes (`AssertionError: 10`). Restores screen brightness on exit.
- **True Display Stealth Mode:** Automatically launches the native camera app on target (`android.media.action.STILL_IMAGE_CAMERA`) and pipes the display viewfinder to PC while keeping the physical screen 100% **OFF** (`--turn-screen-off`).

---

### 7. 📱 Optimized Android Mobile App (`apk/AdbCommander.apk`)
- **Location:** `apk/AdbCommander.apk` (and on your phone at `/sdcard/Download/AdbCommander.apk`).
- **Performance Optimized:** Built with an asynchronous `ExecutorService` thread pool to eliminate UI freezes and ANRs.
- **8 Integrated Tabs:**
  1. **🎮 Remote:** Ergonomic D-Pad, Volume, Back, Home, Recents, and Mobile Touch Swipes (Up, Down, Left, Right).
  2. **📹 CCTV / CAM:** Live camera launch, remote shutter snap, 10s video recording, stealth screen dimming, and real-time live CCTV frame monitor with auto-refresh.
  3. **📁 Files:** Remote `/sdcard/` file manager, 1-click latest photo pull to local phone storage, and quick directory chips (`DCIM`, `Downloads`, `Pictures`).
  4. **🔊 Speaker:** Volume 100% booster, police siren, loud buzzer alarm, beep chime, system ringtone, and audio stop.
  5. **🔒 TCP/IP Lock:** Unlock TCP/IP mode on port 5555, lock port, lock wireless debugging always-ON, and auto-trust client device.
  6. **⚡ Sideload:** Sideload custom APKs onto target devices.
  7. **🌐 Net & Router:** Local Wi-Fi device scanner (no pass needed), Universal Super Router Wi-Fi manager (view & change SSID/password), and **🚀 VIP Speed Acceleration (Max line speed for target device + traffic shaping for other devices)**.
  8. **⚡ Pro Terminal:** High-performance real developer terminal with local/remote modes, quick command chips, history navigation, and clipboard copy.

---

## 🚀 VIP Speed Acceleration & QoS Bandwidth Shaping

Give any device (your PC, phone, or TV) maximum possible line speed and priority while ensuring all other connected devices still work smoothly:
- **⭐ Hardware DSCP Priority:** Marks the VIP device packets with Expedited Forwarding (`EF`), routing it directly through top-priority hardware WMM queues (AC_VO / AC_VI).
- **🐌 Non-Interruptive Traffic Shaping:** Restricts background/other device packets with rate limits (e.g., `150/sec` Moderate, `50/sec` Extreme, `350/sec` Gentle) using `CS1` class, so browsing, messaging, and calls still work on other devices without choking the VIP device's gaming, 4K streaming, or high-speed downloads.
- **Available Across All Tools:**
  - **Web Dashboard (`labs test 2`):** Tab 5 "🚀 VIP Speed Acceleration" & 1-click `[🚀 VIP]` / `[🐌 Throttle]` buttons in the Live Device Table.
  - **Desktop Deck (`tv_deck.py`):** "🚀 VIP Turbo QoS" modal and per-device `[🚀 VIP Boost]` buttons.
  - **Terminal CLI (`adb_commander.py`):** Options 14 (VIP Priority), 15 (Reset / Balance Speeds), and 16 (Throttle / Unthrottle Device).
  - **Android Mobile App (`AdbCommander.apk`):** Tab 7 "🚀 VIP SPEED (MAX)" and "⚖️ BALANCE SPEEDS" one-tap buttons.

---

## ⚡ Quick Start Shortcuts

- **Command Prompt Remote Tool:** Double-click **[`Launch-ADB-Commander.bat`](file:///C:/Users/darsh/Downloads/adb%20final/Launch-ADB-Commander.bat)**.
- **Desktop Graphical Control Deck:** Double-click **[`Launch-TV-Commander.bat`](file:///C:/Users/darsh/Downloads/adb%20final/Launch-TV-Commander.bat)**.
- **Install App on Phone:** Tap **`AdbCommander.apk`** in your phone's Downloads app (`/sdcard/Download/AdbCommander.apk`).

---

## 🔒 Security Commitments & Passcode
- **DevLock Passcode:** `226462`
- **Private DNS Ad-Blocking:** `dns.adguard-dns.com`
- **ADB Debugging:** Hardened and kept enabled (`adb_enabled=1`)
