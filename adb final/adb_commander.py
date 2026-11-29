#!/usr/bin/env python3
"""
ADB Commander Pro - Unified Command Prompt & Terminal Tool
Works on Windows PC, macOS/Linux, and Android Mobile (via Termux).
Supports TVs, Phones, Tablets (Wired USB & Wireless Wi-Fi).

Features:
- Unlock Wireless TCP/IP (Wire -> Wireless)
- Lock Port (5555 or custom)
- Lock Wireless Debugging Always-ON
- Auto-Trust Client Device (Push ADB keys)
- Live CCTV Camera Streaming (Back/Front Camera, Stealth Mode & Mic Audio)
- Record Live Video from Target to PC (.mp4)
- Open Camera & Remote Shutter Snap
- Play Specific Sounds from Device Speaker (Siren, Alarm, Ringtone, Beep, Custom Audio)
- Max Volume Booster
- File Explorer & Pull Files (with 1-Click Latest Photo Pull)
- Sideload APKs with live progress
- Real-time Interactive Terminal Remote (Arrow keys, D-Pad, Swipes)
- Scrcpy / Screen Scrap integration
- Integrated Gemini AI Assistant
"""

import os
import sys
import time
import json
import socket
import shutil
import subprocess
import argparse
import threading
import urllib.request
import urllib.error

# Import Universal Router & Network Scanner Engine
try:
    from router_manager import NetworkScanner, UniversalRouterManager, NonAdbDeviceController, lookup_vendor
except ImportError:
    NetworkScanner = None
    UniversalRouterManager = None
    NonAdbDeviceController = None
    lookup_vendor = None

# ANSI Color Codes
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
DIM = "\033[2m"
MAGENTA = "\033[95m"
RESET = "\033[0m"

# Force UTF-8 stdout/stderr on Windows
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Windows ANSI support enable
if os.name == 'nt':
    os.system('')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")
DOWNLOADS_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
PULLED_DIR = os.path.join(BASE_DIR, "pulled_files")
os.makedirs(PULLED_DIR, exist_ok=True)

# Ensure Termux temporary directory is set so ADB server doesn't crash on Android
if os.path.exists("/data/data/com.termux") or "TERMUX_VERSION" in os.environ:
    os.environ["TMPDIR"] = "/data/data/com.termux/files/usr/tmp"
    os.makedirs("/data/data/com.termux/files/usr/tmp", exist_ok=True)

# ==============================================================================
# Helper Functions & Tool Resolvers
# ==============================================================================
def find_adb():
    """Finds adb executable across standard paths on Windows, Linux, and Termux."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "adb.exe"),
        r"C:\Users\darsh\AppData\Local\Android\Sdk\platform-tools\adb.exe",
        r"C:\Users\darsh\Downloads\scrcpy-win64-v4.1\adb.exe",
        "/data/data/com.termux/files/usr/bin/adb",
        "/system/bin/adb",
        shutil.which("adb.exe") if os.name == 'nt' else None,
        shutil.which("adb")
    ]
    for c in candidates:
        if c and os.path.isfile(c) and os.access(c, os.X_OK if os.name != 'nt' else os.F_OK):
            return c
    return "adb"

def find_scrcpy():
    """Finds scrcpy executable across system paths."""
    candidates = [
        r"C:\Users\darsh\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\scrcpy.exe",
        r"C:\Users\darsh\Downloads\scrcpy-win64-v4.1\scrcpy.exe",
        "/data/data/com.termux/files/usr/bin/scrcpy",
        "/usr/bin/scrcpy",
        shutil.which("scrcpy.exe") if os.name == 'nt' else None,
        shutil.which("scrcpy")
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return "scrcpy"

ADB_BIN = find_adb()
SCRCPY_BIN = find_scrcpy()

def ensure_audio():
    """If running inside Termux on Android, ensures PulseAudio server is running for sound output."""
    is_termux = os.path.exists("/data/data/com.termux") or "TERMUX_VERSION" in os.environ
    if not is_termux:
        return
    tmpdir = "/data/data/com.termux/files/usr/tmp"
    os.environ["TMPDIR"] = tmpdir
    os.makedirs(tmpdir, exist_ok=True)
    os.environ.pop("PULSE_SERVER", None)
    try:
        proc = subprocess.run(["pulseaudio", "--check"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if proc.returncode != 0:
            print(f"{CYAN}[+] Starting PulseAudio server for mobile sound...{RESET}")
            subprocess.run([
                "pulseaudio", "--start",
                "--exit-idle-time=-1"
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(15):
                if subprocess.run(["pulseaudio", "--check"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                    break
                time.sleep(0.1)
    except Exception as e:
        print(f"{YELLOW}[!] PulseAudio notice: {e}{RESET}")

def ensure_termux_x11():
    """If running inside Termux on Android, ensures Termux:X11 display server and PulseAudio are running."""
    is_termux = os.path.exists("/data/data/com.termux") or "TERMUX_VERSION" in os.environ
    env = os.environ.copy()
    if not is_termux:
        return env

    env["DISPLAY"] = ":0"
    ensure_audio()

    # Check if termux-x11 process is active
    try:
        proc = subprocess.run(["pgrep", "-f", "termux-x11"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode != 0:
            print(f"{CYAN}[+] Starting Termux:X11 display server (:0)...{RESET}")
            subprocess.Popen(["termux-x11", ":0", "-ac"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.2)
        
        # Switch / bring Termux:X11 app to foreground so user sees display
        print(f"{CYAN}[+] Launching Termux:X11 window...{RESET}")
        subprocess.run(["am", "start", "-n", "com.termux.x11/com.termux.x11.MainActivity"], 
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)
    except Exception as e:
        print(f"{YELLOW}[!] Termux:X11 notice: {e}{RESET}")

    return env

def load_config():
    default_cfg = {
        "tv_ip": "192.168.1.177",
        "phone_ip": "192.168.1.74",
        "tv_port": 5555,
        "passcode": "226462",
        "gemini_api_key": "AQ.Ab8RN6IPXhRmzadtEmAqYsjINDre16FVUbjR6PgPENTzCk5FUw",
        "gemini_model": "gemini-2.5-flash"
    }
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_cfg.update(data)
        except Exception:
            pass
    return default_cfg

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

# ==============================================================================
# ADB Controller Engine
# ==============================================================================
class AdbCommander:
    def __init__(self, target=None):
        self.config = load_config()
        self.target = target or f"{self.config.get('phone_ip', '192.168.1.74')}:{self.config.get('tv_port', 5555)}"

    def set_target(self, target_str):
        self.target = target_str
        if ":" in target_str:
            parts = target_str.split(":")
            if "phone" in target_str.lower():
                self.config["phone_ip"] = parts[0]
            else:
                self.config["tv_ip"] = parts[0]
            try:
                self.config["tv_port"] = int(parts[1])
            except ValueError:
                pass
            save_config(self.config)

    def run_cmd(self, args, timeout=20):
        """Runs an adb command targeting the current device."""
        cmd = [ADB_BIN]
        if self.target and self.target != "auto":
            cmd.extend(["-s", self.target])
        cmd.extend(args)

        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace"
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except subprocess.TimeoutExpired:
            return -1, "", "Command timed out"
        except Exception as e:
            return -1, "", str(e)

    def raw_adb(self, args, timeout=15):
        """Runs adb without target flag (e.g. adb devices, adb connect)."""
        cmd = [ADB_BIN] + args
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace"
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except Exception as e:
            return -1, "", str(e)

    def shell(self, cmd_str, timeout=20):
        code, out, err = self.run_cmd(["shell", cmd_str], timeout=timeout)
        return out if code == 0 else (out or err)

    def list_devices(self):
        code, out, err = self.raw_adb(["devices", "-l"])
        devices = []
        if code == 0:
            lines = out.strip().split("\n")[1:]
            for line in lines:
                parts = line.strip().split()
                if len(parts) >= 2:
                    dev_id = parts[0]
                    state = parts[1]
                    info = " ".join(parts[2:]) if len(parts) > 2 else ""
                    dev_type = "Wireless" if ":" in dev_id else "Wired USB"
                    devices.append({
                        "id": dev_id,
                        "state": state,
                        "type": dev_type,
                        "info": info
                    })
        return devices

    def connect(self, ip_port=None):
        target = ip_port or self.target
        if ":" not in target:
            target = f"{target}:5555"
        print(f"\n{CYAN}[+] Connecting to wireless target: {target}...{RESET}")
        code, out, err = self.raw_adb(["connect", target])
        if "connected" in out.lower() and "cannot" not in out.lower() and "failed" not in out.lower():
            self.set_target(target)
            return True, out
        return False, err or out

    def disconnect(self, ip_port=None):
        target = ip_port or self.target
        code, out, err = self.raw_adb(["disconnect", target])
        return code == 0, out or err

    # --------------------------------------------------------------------------
    # TCP/IP & Lockdown
    # --------------------------------------------------------------------------
    def unlock_tcpip(self, port=5555):
        print(f"\n{BOLD}{CYAN}=== UNLOCKING WIRELESS TCP/IP (Wire -> Wireless) ==={RESET}")
        devices = self.list_devices()
        wired = [d for d in devices if d['type'] == 'Wired USB' and d['state'] == 'device']

        target_serial = None
        if wired:
            target_serial = wired[0]['id']
            print(f"{GREEN}[OK] Detected Wired USB Device: {target_serial}{RESET}")
        else:
            if self.target:
                target_serial = self.target
                print(f"{YELLOW}[!] No wired USB found. Using active target: {target_serial}{RESET}")
            else:
                print(f"{RED}[ERROR] No device connected via USB or Wi-Fi to unlock!{RESET}")
                return False

        print(f"{CYAN}[1/4] Retrieving target device Wi-Fi IP address...{RESET}")
        ip_out = self.shell("ip route 2>/dev/null || ip addr show wlan0 2>/dev/null")
        dev_ip = None
        for token in ip_out.split():
            if token.count(".") == 3 and not token.startswith("127.") and not token.endswith(".255"):
                clean = token.split("/")[0]
                if clean != "0.0.0.0":
                    dev_ip = clean
                    break

        if not dev_ip:
            dev_ip = self.config.get("phone_ip", "192.168.1.74")
            print(f"{YELLOW}[!] Could not auto-detect Wi-Fi IP. Defaulting to profile: {dev_ip}{RESET}")
        else:
            print(f"{GREEN}[OK] Discovered Device IP: {dev_ip}{RESET}")

        print(f"{CYAN}[2/4] Restarting ADB daemon in TCP/IP mode on port {port}...{RESET}")
        cmd = [ADB_BIN]
        if target_serial:
            cmd.extend(["-s", target_serial])
        cmd.extend(["tcpip", str(port)])
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(2)

        print(f"{CYAN}[3/4] Locking port and enforcing always-ON wireless debugging...{RESET}")
        self.shell(f"setprop service.adb.tcp.port {port}")
        self.shell(f"setprop persist.adb.tcp.port {port}")
        self.shell("settings put global adb_wifi_enabled 1")
        self.shell("settings put global adb_enabled 1")

        print(f"{CYAN}[4/4] Connecting over Wi-Fi to {dev_ip}:{port}...{RESET}")
        time.sleep(1)
        ok, res = self.connect(f"{dev_ip}:{port}")
        if ok:
            print(f"\n{BOLD}{GREEN}======================================================================{RESET}")
            print(f"{BOLD}{GREEN}[SUCCESS] WIRELESS TCP/IP UNLOCKED & CONNECTED TO {dev_ip}:{port}!{RESET}")
            print(f"{GREEN}You can now UNPLUG the USB wire. The device remains wirelessly connected.{RESET}")
            print(f"{BOLD}{GREEN}======================================================================{RESET}")
            return True
        else:
            print(f"{YELLOW}[!] Wi-Fi connection returned: {res}. Please verify target IP.{RESET}")
            return False

    def lock_port(self, port=5555):
        print(f"\n{CYAN}[+] Locking ADB TCP Port to {port}...{RESET}")
        self.shell(f"setprop service.adb.tcp.port {port}")
        self.shell(f"setprop persist.adb.tcp.port {port}")
        check = self.shell("getprop persist.adb.tcp.port")
        print(f"{GREEN}[OK] persist.adb.tcp.port = {check}{RESET}")

    def lock_wireless_always(self):
        print(f"\n{CYAN}[+] Locking Wireless Debugging Always ON...{RESET}")
        self.shell("settings put global adb_wifi_enabled 1")
        self.shell("settings put global adb_enabled 1")
        print(f"{GREEN}[OK] Wireless debugging locked (adb_wifi_enabled=1, adb_enabled=1).{RESET}")

    def auto_trust(self):
        print(f"\n{CYAN}[+] Auto-Trusting Client Device (Pushing RSA keys)...{RESET}")
        user_home = os.path.expanduser("~")
        pubkey_path = os.path.join(user_home, ".android", "adbkey.pub")
        if not os.path.isfile(pubkey_path):
            print(f"{YELLOW}[!] No adbkey.pub found in {pubkey_path}.{RESET}")
            return False

        with open(pubkey_path, "r", encoding="utf-8") as f:
            pub_data = f.read().strip()

        remote_keys = "/data/misc/adb/adb_keys"
        cur = self.shell(f"cat {remote_keys} 2>/dev/null")
        if pub_data not in cur:
            self.shell(f"echo '{pub_data}' >> {remote_keys}")
            self.shell(f"chmod 640 {remote_keys}")
            print(f"{GREEN}[OK] RSA key appended to {remote_keys}. Silent trust active!{RESET}")
        else:
            print(f"{GREEN}[OK] Device already trusts this machine's public key.{RESET}")
        return True

    # --------------------------------------------------------------------------
    # Camera & CCTV Live Streaming
    # --------------------------------------------------------------------------
    def open_camera(self, mode="photo"):
        """Opens native camera app on target device."""
        action = "android.media.action.STILL_IMAGE_CAMERA" if mode == "photo" else "android.media.action.VIDEO_CAMERA"
        print(f"\n{CYAN}[+] Opening Camera on {self.target} ({mode} mode)...{RESET}")
        self.shell(f"am start -a {action}")
        print(f"{GREEN}[OK] Camera launched on target screen.{RESET}")

    def snap_photo(self):
        """Triggers shutter to take a photo."""
        print(f"\n{CYAN}[+] Triggering Camera Shutter...{RESET}")
        self.shell("input keyevent 27 || input keyevent 24")
        print(f"{GREEN}[OK] Photo shutter triggered.{RESET}")

    def launch_cctv(self, facing="back", stealth=False, record=False, out_file=None, mode="sensor"):
        """
        Launches Live CCTV stream from device camera straight to PC using Scrcpy.
        Includes live microphone audio forwarding!
        Supports:
          mode="sensor": Direct camera sensor stream. When stealth=True, dims screen brightness to 0.
          mode="display_stealth": Opens native camera with screen 100% OFF (--turn-screen-off).
        """
        if not os.path.isfile(SCRCPY_BIN):
            print(f"{RED}[!] Scrcpy binary not found at: {SCRCPY_BIN}{RESET}")
            return False

        title = f"CCTV LIVE - {self.target} ({facing.upper()} CAM)"
        if stealth:
            title += f" [STEALTH ({mode.upper()})]"

        print(f"\n{BOLD}{CYAN}======================================================================{RESET}")
        print(f"{BOLD}{CYAN}      ★ LAUNCHING LIVE CCTV MONITOR ({facing.upper()} CAMERA) ★{RESET}")
        print(f"{DIM}Target:{RESET} {self.target} | {DIM}Stealth Mode:{RESET} {stealth} ({mode}) | {DIM}Mic Audio:{RESET} ON")
        if record:
            out_file = out_file or os.path.join(DOWNLOADS_DIR, f"cctv_{int(time.time())}.mp4")
            print(f"{DIM}Recording to:{RESET} {out_file}")
        print(f"{BOLD}{CYAN}======================================================================{RESET}")

        if mode == "display_stealth":
            # True Display Stealth: Native Camera App running with screen 100% OFF
            print(f"{CYAN}[+] Launching native camera and keeping screen 100% OFF...{RESET}")
            self.shell("am start -a android.media.action.STILL_IMAGE_CAMERA")
            cmd = [
                SCRCPY_BIN,
                "-s", self.target,
                f"--window-title={title}",
                "--turn-screen-off",
                "--stay-awake",
                "--audio-source=mic"
            ]
        else:
            # Sensor Mode: Scrcpy raw camera sensor pipeline
            cmd = [
                SCRCPY_BIN,
                "-s", self.target,
                f"--window-title={title}",
                "--video-source=camera",
                f"--camera-facing={facing}",
                "--camera-size=1920x1080",
                "--camera-fps=30",
                "--audio-source=mic",
                "--stay-awake"
            ]
            if stealth:
                print(f"{YELLOW}[i] Dimming phone screen to zero for sensor stealth...{RESET}")
                self.shell("settings put system screen_brightness_mode 0; settings put system screen_brightness 0")

        if record and out_file:
            cmd.append(f"--record={out_file}")

        env = ensure_termux_x11()

        try:
            def run_scrcpy_proc():
                p = subprocess.Popen(cmd, env=env)
                p.wait()
                if stealth and mode != "display_stealth":
                    self.shell("settings put system screen_brightness 128")

            threading.Thread(target=run_scrcpy_proc, daemon=True).start()
            print(f"{GREEN}[OK] CCTV monitor process launched successfully.{RESET}")
            if stealth and mode == "display_stealth":
                print(f"{GREEN}[i] Target phone display is 100% OFF. Video & Mic streaming to PC.{RESET}")
            elif stealth:
                print(f"{YELLOW}[i] Target screen dimmed to dark. Restores automatically on close.{RESET}")
            return True
        except Exception as e:
            print(f"{RED}[!] Failed to launch Scrcpy CCTV: {e}{RESET}")
            return False

    def record_live_screen(self, duration=15, out_file=None):
        """Records live screen video for N seconds and pulls it to PC."""
        out_file = out_file or os.path.join(DOWNLOADS_DIR, f"screen_record_{int(time.time())}.mp4")
        remote_file = "/sdcard/live_screenrecord.mp4"
        print(f"\n{CYAN}[+] Recording live video on {self.target} for {duration} seconds...{RESET}")
        print(f"{DIM}Running screenrecord on device...{RESET}")
        self.shell(f"screenrecord --time-limit {duration} --bit-rate 6000000 {remote_file}", timeout=duration + 10)

        print(f"{CYAN}[+] Pulling recorded video to PC: {out_file}...{RESET}")
        code, out, err = self.run_cmd(["pull", remote_file, out_file], timeout=60)
        self.shell(f"rm -f {remote_file}")

        if code == 0 and os.path.isfile(out_file):
            size_kb = os.path.getsize(out_file) // 1024
            print(f"{BOLD}{GREEN}[OK] Video saved to: {out_file} ({size_kb} KB){RESET}")
            return out_file
        else:
            print(f"{RED}[!] Failed to pull video: {err or out}{RESET}")
            return None

    # --------------------------------------------------------------------------
    # Speaker & Audio Controls
    # --------------------------------------------------------------------------
    def set_speaker_volume(self, level=15):
        """Sets device media (stream 3) and alarm (stream 4) volume to level (max 15)."""
        print(f"\n{CYAN}[+] Boosting speaker volume to {level}/15 (MAX)...{RESET}")
        self.shell(f"cmd media_session volume --stream 3 --set {level}")
        self.shell(f"cmd media_session volume --stream 4 --set {level}")
        print(f"{GREEN}[OK] Media and Alarm volume set to {level}.{RESET}")

    def play_sound(self, sound_type="siren"):
        """Plays a specific sound on target device speaker at MAX volume."""
        self.set_speaker_volume(15)
        print(f"\n{CYAN}[+] Triggering sound playback: '{sound_type}'...{RESET}")

        sound_map = {
            "siren": os.path.join(SOUNDS_DIR, "police_siren.wav"),
            "alarm": os.path.join(SOUNDS_DIR, "loud_alarm.wav"),
            "beep": os.path.join(SOUNDS_DIR, "beep_alert.wav"),
            "sonar": os.path.join(SOUNDS_DIR, "sonar_ping.wav"),
        }

        local_path = sound_map.get(sound_type.lower())
        if not local_path and os.path.isfile(sound_type):
            local_path = sound_type

        if local_path and os.path.isfile(local_path):
            remote_tmp = f"/data/local/tmp/{os.path.basename(local_path)}"
            print(f"{DIM}Pushing audio asset to target ({remote_tmp})...{RESET}")
            self.run_cmd(["push", local_path, remote_tmp])
            print(f"{DIM}Playing audio over speaker...{RESET}")
            self.shell(f"am start -a android.intent.action.VIEW -d file://{remote_tmp} -t audio/wav")
            print(f"{BOLD}{GREEN}[OK] Audio playback started on device speaker!{RESET}")
            return True
        elif sound_type.lower() == "ringtone":
            print(f"{DIM}Playing built-in system ringtone...{RESET}")
            self.shell("am start -a android.intent.action.VIEW -d file:///system/media/audio/ringtones/POCO.ogg -t audio/* || am start -a android.intent.action.VIEW -d file:///system/media/audio/alarms/AlarmClock.ogg -t audio/*")
            print(f"{BOLD}{GREEN}[OK] System ringtone triggered!{RESET}")
            return True
        else:
            print(f"{RED}[!] Sound '{sound_type}' not found.{RESET}")
            return False

    def stop_audio(self):
        """Stops all media playback and returns to home screen."""
        print(f"\n{CYAN}[+] Stopping all audio playback...{RESET}")
        self.shell("input keyevent 86") # KEYCODE_MEDIA_STOP
        self.shell("input keyevent 127") # KEYCODE_MEDIA_PAUSE
        self.shell("input keyevent 3") # KEYCODE_HOME
        print(f"{GREEN}[OK] Audio playback stopped.{RESET}")

    # --------------------------------------------------------------------------
    # File Manager & Pull Files
    # --------------------------------------------------------------------------
    def list_remote_files(self, remote_path="/sdcard/"):
        """Lists files in remote directory."""
        raw = self.shell(f"ls -la '{remote_path}'")
        return raw

    def pull_file(self, remote_path, local_dest=None):
        """Pulls a file from target device to PC."""
        fname = os.path.basename(remote_path.rstrip("/"))
        local_dest = local_dest or os.path.join(PULLED_DIR, fname)
        print(f"\n{CYAN}[+] Pulling '{remote_path}' -> '{local_dest}'...{RESET}")
        code, out, err = self.run_cmd(["pull", remote_path, local_dest], timeout=120)
        if code == 0 and os.path.exists(local_dest):
            size = os.path.getsize(local_dest) if os.path.isfile(local_dest) else 0
            print(f"{BOLD}{GREEN}[OK] Successfully pulled file: {local_dest} ({size} bytes){RESET}")
            return True, local_dest
        else:
            print(f"{RED}[!] Pull failed: {err or out}{RESET}")
            return False, err or out

    def pull_latest_photo(self, local_dest=None):
        """Finds the newest photo in /sdcard/DCIM/Camera/ or /sdcard/Pictures/ and pulls it."""
        print(f"\n{CYAN}[+] Searching for latest photo on target device...{RESET}")
        # Search DCIM/Camera, Pictures, and Downloads
        find_cmd = "ls -t /sdcard/DCIM/Camera/* /sdcard/Pictures/* /sdcard/Download/* 2>/dev/null | head -n 1"
        latest = self.shell(find_cmd).strip()
        if not latest or "No such file" in latest or "*" in latest:
            print(f"{YELLOW}[!] No recent photos found in camera/pictures folders.{RESET}")
            return False, None

        print(f"{GREEN}[OK] Found latest photo: {latest}{RESET}")
        fname = os.path.basename(latest)
        dest = local_dest or os.path.join(PULLED_DIR, fname)
        return self.pull_file(latest, dest)

    # --------------------------------------------------------------------------
    # Sideload, Mirror & Navigation
    # --------------------------------------------------------------------------
    def sideload_apk(self, local_path):
        if not os.path.isfile(local_path):
            print(f"{RED}[!] APK file not found at: {local_path}{RESET}")
            return False, "File not found"

        fname = os.path.basename(local_path)
        remote_tmp = f"/data/local/tmp/{fname}"
        print(f"\n{CYAN}[+] Sideloading {fname} onto {self.target}...{RESET}")
        print(f"{DIM}[1/2] Pushing APK to target ({remote_tmp})...{RESET}")

        code, out, err = self.run_cmd(["push", local_path, remote_tmp], timeout=120)
        if code != 0:
            print(f"{RED}[!] Push failed: {err or out}{RESET}")
            return False, err or out

        print(f"{DIM}[2/2] Installing package on target...{RESET}")
        install_res = self.shell(f"pm install -r -g '{remote_tmp}'", timeout=120)
        self.shell(f"rm -f '{remote_tmp}'")

        if "Success" in install_res:
            print(f"{BOLD}{GREEN}[OK] SUCCESS! {fname} installed successfully.{RESET}")
            return True, install_res
        else:
            print(f"{RED}[!] Installation failed: {install_res}{RESET}")
            return False, install_res

    def launch_scrcpy(self):
        scrcpy_path = shutil.which("scrcpy") or SCRCPY_BIN
        if not shutil.which(scrcpy_path) and not os.path.isfile(scrcpy_path):
            print(f"{RED}[!] Scrcpy not found at: {SCRCPY_BIN}{RESET}")
            return False

        if self.target and ":" in self.target:
            print(f"{CYAN}[+] Connecting ADB to {self.target}...{RESET}")
            self.raw_adb(["connect", self.target], timeout=6)

        env = ensure_termux_x11()
        ensure_audio()

        print(f"\n{CYAN}[+] Launching Scrcpy Mirror for {self.target}...{RESET}")
        print(f"{GREEN}[i] Audio configured: Playing on BOTH TV & Phone simultaneously (--audio-dup).{RESET}")
        cmd = [
            scrcpy_path,
            "-s", self.target,
            "--audio-source=playback",
            "--audio-dup",
            "--stay-awake",
            "--max-fps=60",
            "--video-bit-rate=8M"
        ]
        try:
            subprocess.Popen(cmd, env=env)
            print(f"{GREEN}[OK] Scrcpy mirror window opened (Audio playing on both TV and Phone).{RESET}")
            return True
        except Exception as e:
            print(f"{RED}[!] Error launching Scrcpy: {e}{RESET}")
            return False

    def launch_voice_surveillance(self, buffer_ms=40):
        """
        Captures real-time audio from target microphone and streams it live to phone/client speaker.
        Zero video overhead, low latency.
        """
        scrcpy_path = shutil.which("scrcpy") or SCRCPY_BIN
        if not shutil.which(scrcpy_path) and not os.path.isfile(scrcpy_path):
            print(f"{RED}[!] Scrcpy not found at: {SCRCPY_BIN}{RESET}")
            return False

        if self.target and ":" in self.target:
            print(f"{CYAN}[+] Connecting ADB to {self.target}...{RESET}")
            self.raw_adb(["connect", self.target], timeout=6)

        ensure_audio()

        env = os.environ.copy()
        env["SDL_VIDEODRIVER"] = "dummy"
        env["TMPDIR"] = "/data/data/com.termux/files/usr/tmp"
        env.pop("PULSE_SERVER", None)

        print(f"\n{BOLD}{MAGENTA}======================================================================{RESET}")
        print(f"{BOLD}{MAGENTA}      🎙️ LIVE VOICE SURVEILLANCE ACTIVE (MICROPHONE STREAM) ★{RESET}")
        print(f"{DIM}Target:{RESET} {self.target} | {DIM}Source:{RESET} Target Mic | {DIM}Latency:{RESET} {buffer_ms}ms")
        print(f"{YELLOW}[i] Streaming live room voice/audio from target microphone to your phone.{RESET}")
        print(f"{DIM}Press Ctrl+C in this terminal anytime to stop listening.{RESET}")
        print(f"{BOLD}{MAGENTA}======================================================================{RESET}\n")

        cmd = [
            scrcpy_path,
            "-s", self.target,
            "--no-video",
            "--no-window",
            "--audio-source=mic",
            f"--audio-buffer={buffer_ms}",
            "--stay-awake"
        ]

        try:
            p = subprocess.Popen(cmd, env=env)
            try:
                p.wait()
            except KeyboardInterrupt:
                p.terminate()
                print(f"\n{YELLOW}[OK] Voice surveillance stopped.{RESET}")
            return True
        except Exception as e:
            print(f"{RED}[!] Error launching Voice Surveillance: {e}{RESET}")
            return False

    def capture_screen_scrap(self, out_path="screen_scrap.png"):
        print(f"\n{CYAN}[+] Capturing screen scrap from {self.target}...{RESET}")
        remote_png = "/data/local/tmp/screen_scrap.png"
        self.shell(f"screencap -p '{remote_png}'")
        code, out, err = self.run_cmd(["pull", remote_png, out_path])
        self.shell(f"rm -f '{remote_png}'")
        if code == 0 and os.path.isfile(out_path):
            print(f"{BOLD}{GREEN}[OK] Saved snapshot to: {out_path} ({os.path.getsize(out_path)} bytes){RESET}")
            return out_path
        else:
            print(f"{RED}[!] Capture failed: {err or out}{RESET}")
            return None

    def send_key(self, keycode):
        return self.shell(f"input keyevent {keycode}")

    def send_swipe(self, direction):
        swipes = {
            "up": "input swipe 500 1200 500 400 300",
            "down": "input swipe 500 400 500 1200 300",
            "left": "input swipe 800 600 200 600 300",
            "right": "input swipe 200 600 800 600 300"
        }
        cmd = swipes.get(direction.lower())
        if cmd:
            return self.shell(cmd)

# ==============================================================================
# Gemini Assistant
# ==============================================================================
def ask_gemini(prompt, config):
    api_key = config.get("gemini_api_key")
    model = config.get("gemini_model", "gemini-2.5-flash")
    if not api_key:
        return "Gemini API key is not configured in config.json."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    sys_instruction = (
        "You are ADB Commander AI, an expert Android and Android TV engineer. "
        "Provide direct, concise, and accurate ADB commands and troubleshooting instructions."
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": f"{sys_instruction}\n\nUser Question: {prompt}"}]}]
    }

    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        return f"Error contacting Gemini: {e}"

# ==============================================================================
# Interactive Remote Loop
# ==============================================================================
def run_interactive_remote(commander):
    print(f"\n{BOLD}{YELLOW}======================================================================{RESET}")
    print(f"{BOLD}{YELLOW}            ★ REAL-TIME INTERACTIVE REMOTE CONTROLLER ★              {RESET}")
    print(f"{DIM}Target: {commander.target} | Press 'q' or Ctrl+C to return to menu{RESET}")
    print(f"{BOLD}{YELLOW}======================================================================{RESET}")
    print(f" Controls: {CYAN}Arrow Keys{RESET} (D-Pad) | {GREEN}Enter/Space{RESET} (OK) | {YELLOW}Backspace/Esc{RESET} (Back)")
    print(f" System:   {CYAN}h{RESET} (Home) | {CYAN}r{RESET} (Recents) | {CYAN}m{RESET} (Menu) | {RED}p{RESET} (Power) | {CYAN}+/-{RESET} (Vol)")
    print(f" Swipes:   {MAGENTA}w{RESET} (Up) | {MAGENTA}s{RESET} (Down) | {MAGENTA}a{RESET} (Left) | {MAGENTA}d{RESET} (Right) | {CYAN}t{RESET} (Type Text)")
    print(f"{BOLD}{YELLOW}----------------------------------------------------------------------{RESET}\n")

    if os.name == 'nt':
        import msvcrt
        while True:
            try:
                ch = msvcrt.getch()
                if ch in (b'\x00', b'\xe0'):
                    key2 = msvcrt.getch()
                    if key2 == b'H':
                        commander.send_key(19)
                        print(f"{CYAN}▲ UP{RESET}", end="\r", flush=True)
                    elif key2 == b'P':
                        commander.send_key(20)
                        print(f"{CYAN}▼ DOWN{RESET}", end="\r", flush=True)
                    elif key2 == b'K':
                        commander.send_key(21)
                        print(f"{CYAN}◀ LEFT{RESET}", end="\r", flush=True)
                    elif key2 == b'M':
                        commander.send_key(22)
                        print(f"{CYAN}▶ RIGHT{RESET}", end="\r", flush=True)
                else:
                    key = ch.decode('utf-8', errors='ignore').lower()
                    if key in ('q', '\x03'):
                        print("\nExiting remote mode...")
                        break
                    elif key in ('\r', ' '):
                        commander.send_key(66)
                        print(f"{GREEN}● OK{RESET}", end="\r", flush=True)
                    elif key in ('\x08', '\x1b'):
                        commander.send_key(4)
                        print(f"{YELLOW}< BACK{RESET}", end="\r", flush=True)
                    elif key == 'h':
                        commander.send_key(3)
                        print(f"{GREEN}[HOME] HOME{RESET}", end="\r", flush=True)
                    elif key == 'r':
                        commander.send_key(187)
                        print(f"{CYAN}[RECENTS] RECENTS{RESET}", end="\r", flush=True)
                    elif key == 'm':
                        commander.send_key(82)
                        print(f"{CYAN}[MENU] MENU{RESET}", end="\r", flush=True)
                    elif key == 'p':
                        commander.send_key(26)
                        print(f"{RED}[PWR] POWER{RESET}", end="\r", flush=True)
                    elif key == '+':
                        commander.send_key(24)
                        print(f"{CYAN}[V+] VOL+{RESET}", end="\r", flush=True)
                    elif key == '-':
                        commander.send_key(25)
                        print(f"{CYAN}[V-] VOL-{RESET}", end="\r", flush=True)
                    elif key == 'w':
                        commander.send_swipe('up')
                        print(f"{MAGENTA}↑ SWIPE UP{RESET}", end="\r", flush=True)
                    elif key == 's':
                        commander.send_swipe('down')
                        print(f"{MAGENTA}↓ SWIPE DOWN{RESET}", end="\r", flush=True)
                    elif key == 'a':
                        commander.send_swipe('left')
                        print(f"{MAGENTA}← SWIPE LEFT{RESET}", end="\r", flush=True)
                    elif key == 'd':
                        commander.send_swipe('right')
                        print(f"{MAGENTA}→ SWIPE RIGHT{RESET}", end="\r", flush=True)
                    elif key == 't':
                        print("\nType text to send to target: ", end="", flush=True)
                        user_text = sys.stdin.readline().strip()
                        if user_text:
                            escaped = user_text.replace(" ", "%s").replace("&", "\\&").replace("\"", "\\\"")
                            commander.shell(f"input text {escaped}")
                            print(f"{GREEN}[OK] Sent text: {user_text}{RESET}\n")
            except KeyboardInterrupt:
                break
    else:
        import tty
        import termios
        import select
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch == '\x1b':
                    dr, dw, de = select.select([sys.stdin], [], [], 0.1)
                    if dr:
                        ch2 = sys.stdin.read(1)
                        if ch2 == '[':
                            ch3 = sys.stdin.read(1)
                            if ch3 == 'A':
                                commander.send_key(19)
                                print(f"{CYAN}▲ UP{RESET}", end="\r", flush=True)
                            elif ch3 == 'B':
                                commander.send_key(20)
                                print(f"{CYAN}▼ DOWN{RESET}", end="\r", flush=True)
                            elif ch3 == 'D':
                                commander.send_key(21)
                                print(f"{CYAN}◀ LEFT{RESET}", end="\r", flush=True)
                            elif ch3 == 'C':
                                commander.send_key(22)
                                print(f"{CYAN}▶ RIGHT{RESET}", end="\r", flush=True)
                    else:
                        commander.send_key(4)
                        print(f"{YELLOW}< BACK{RESET}", end="\r", flush=True)
                else:
                    key = ch.lower()
                    if key in ('q', '\x03'):
                        print("\nExiting remote mode...")
                        break
                    elif key in ('\r', '\n', ' '):
                        commander.send_key(66)
                        print(f"{GREEN}● OK{RESET}", end="\r", flush=True)
                    elif key in ('\x7f', '\x08'):
                        commander.send_key(4)
                        print(f"{YELLOW}< BACK{RESET}", end="\r", flush=True)
                    elif key == 'h':
                        commander.send_key(3)
                        print(f"{GREEN}[HOME] HOME{RESET}", end="\r", flush=True)
                    elif key == 'r':
                        commander.send_key(187)
                        print(f"{CYAN}[RECENTS] RECENTS{RESET}", end="\r", flush=True)
                    elif key == 'm':
                        commander.send_key(82)
                        print(f"{CYAN}[MENU] MENU{RESET}", end="\r", flush=True)
                    elif key == 'p':
                        commander.send_key(26)
                        print(f"{RED}[PWR] POWER{RESET}", end="\r", flush=True)
                    elif key == '+':
                        commander.send_key(24)
                        print(f"{CYAN}[V+] VOL+{RESET}", end="\r", flush=True)
                    elif key == '-':
                        commander.send_key(25)
                        print(f"{CYAN}[V-] VOL-{RESET}", end="\r", flush=True)
                    elif key == 'w':
                        commander.send_swipe('up')
                        print(f"{MAGENTA}↑ SWIPE UP{RESET}", end="\r", flush=True)
                    elif key == 's':
                        commander.send_swipe('down')
                        print(f"{MAGENTA}↓ SWIPE DOWN{RESET}", end="\r", flush=True)
                    elif key == 'a':
                        commander.send_swipe('left')
                        print(f"{MAGENTA}← SWIPE LEFT{RESET}", end="\r", flush=True)
                    elif key == 'd':
                        commander.send_swipe('right')
                        print(f"{MAGENTA}→ SWIPE RIGHT{RESET}", end="\r", flush=True)
                    elif key == 't':
                        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
                        print("\nType text to send to target: ", end="", flush=True)
                        user_text = sys.stdin.readline().strip()
                        if user_text:
                            escaped = user_text.replace(" ", "%s").replace("&", "\\&").replace("\"", "\\\"")
                            commander.shell(f"input text {escaped}")
                            print(f"{GREEN}[OK] Sent text: {user_text}{RESET}\n")
                        tty.setcbreak(fd)
        except KeyboardInterrupt:
            pass
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

# ==============================================================================
# Network Scanner & Universal Router Engine Helpers
# ==============================================================================
def scan_network_menu(commander):
    if not NetworkScanner:
        print(f"{RED}[!] NetworkScanner module not loaded.{RESET}")
        return
    print(f"\n{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{BOLD}{CYAN}      🔍 LOCAL WI-FI DEVICE DISCOVERY (NO PASSWORD NEEDED) ★{RESET}")
    print(f"{DIM}Multi-threaded Subnet Sweep + Local ARP Table Analysis{RESET}")
    print(f"{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{CYAN}[+] Scanning local subnet and ARP table...{RESET}")
    
    devs = NetworkScanner.scan()
    print(f"\n{BOLD}{GREEN}Found {len(devs)} Connected Devices on Wi-Fi:{RESET}")
    print(f"{'#':<3} {'IP Address':<16} {'MAC Address':<20} {'Vendor / Device Type':<30}")
    print("-" * 72)
    for idx, d in enumerate(devs):
        print(f"[{idx+1:<2}] {d['ip']:<16} {d['mac']:<20} {d['vendor']:<30}")
    print("-" * 72)
    sel = input(f"\nEnter device # to set as ADB target (or press Enter to skip): ").strip()
    if sel.isdigit() and 1 <= int(sel) <= len(devs):
        chosen_ip = devs[int(sel)-1]['ip']
        commander.set_target(chosen_ip)
        print(f"{GREEN}[OK] ADB Active target set to {chosen_ip}:5555{RESET}")

def router_manager_menu():
    if not UniversalRouterManager:
        print(f"{RED}[!] UniversalRouterManager module not loaded.{RESET}")
        return
    local_ip, gateway_ip = NetworkScanner.get_local_ip_and_gateway() if NetworkScanner else ("192.168.1.100", "192.168.1.1")
    print(f"\n{BOLD}{MAGENTA}======================================================================{RESET}")
    print(f"{BOLD}{MAGENTA}             📡 UNIVERSAL SUPER ROUTER & WI-FI MANAGER ★{RESET}")
    print(f"{DIM}Universal UBUS/OpenWrt/Airtel/Nokia/GX/TP-Link/Sercomm/Jio/Generic{RESET}")
    print(f"{BOLD}{MAGENTA}======================================================================{RESET}")
    r_ip = input(f"Enter Router IP [{gateway_ip}]: ").strip() or gateway_ip
    r_user = input("Enter Router Username [admin]: ").strip() or "admin"
    r_pass = input("Enter Router Password [default: Darshil@123]: ").strip() or "Darshil@123"

    router = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
    print(f"\n{CYAN}[+] Authenticating with router at {r_ip}...{RESET}")
    ok, msg = router.login()
    if not ok:
        print(f"{RED}[!] Router login failed: {msg}{RESET}")
        return
    print(f"{GREEN}[OK] Authenticated successfully with router!{RESET}")

    while True:
        print(f"\n{BOLD}{CYAN}--- UNIVERSAL SUPER ROUTER CONTROLS ({r_ip}) ---{RESET}")
        print("  1. 📶 View Current Wi-Fi SSIDs & Passwords")
        print("  2. ✏️  Change Wi-Fi SSID & Password (2.4GHz / 5GHz)")
        print("  3. 👥 Live Connected Devices (Bands, DHCP & Blocked Status)")
        print("  4. 🚫 Cut Internet for Device (Instant DROP Firewall Rule)")
        print("  5. ✅ Restore Internet Access for Blocked Device")
        print("  6. ⚡ Wake-on-LAN (WOL) Magic Packet (Zero-ADB)")
        print("  7. 🔍 Deep Port Scan & Service Fingerprinting (Zero-ADB)")
        print("  8. 📺 Smart TV DIAL Media Launcher (Cast YouTube without ADB)")
        print("  9. 📡 Ping Device Latency & Packet Loss Monitor")
        print(" 10. 🔀 WAN Port Forwarding Manager (Virtual Server / DNAT)")
        print(" 11. 📌 Static IP DHCP Reservations (MAC Binding)")
        print(" 12. 📻 Wi-Fi Radios Toggle & WPS Push-Button (2m)")
        print(" 13. 📊 Router Health Telemetry (CPU, RAM, Uptime) & Reboot")
        print(" 14. 🚀 VIP Device Speed Acceleration (Max Speed + Throttle Others)")
        print(" 15. ⚖️  Reset / Balance Speeds (Disable VIP & Restore Equal Speeds)")
        print(" 16. 🐌 Throttle / Unthrottle a Specific Device")
        print(" 17. 🔙 Return to Main Menu")

        sub = input("\nSelect Option (1-17): ").strip()

        if sub == "1":
            wifi = router.get_wifi_settings()
            if wifi.get("success"):
                print(f"\n{BOLD}{GREEN}=== ROUTER WI-FI CONFIGURATION ==={RESET}")
                print(f"2.4 GHz SSID:     {BOLD}{wifi.get('ssid_24')}{RESET}")
                print(f"2.4 GHz Password: {BOLD}{wifi.get('key_24')}{RESET}")
                print(f"5 GHz SSID:       {BOLD}{wifi.get('ssid_5')}{RESET}")
                print(f"5 GHz Password:   {BOLD}{wifi.get('key_5')}{RESET}")
            else:
                print(f"{RED}[!] Could not retrieve Wi-Fi settings: {wifi.get('error')}{RESET}")

        elif sub == "2":
            new_ssid = input("Enter New Wi-Fi SSID (Name): ").strip()
            new_pass = input("Enter New Wi-Fi Password (min 8 chars): ").strip()
            band = input("Apply to (both / 2.4g / 5g) [both]: ").strip().lower() or "both"
            if not new_ssid or len(new_pass) < 8:
                print(f"{RED}[!] Invalid SSID or password too short (min 8 chars).{RESET}")
                continue
            confirm = input(f"Are you sure you want to change Wi-Fi to '{new_ssid}'? (y/N): ").strip().lower()
            if confirm == "y":
                print(f"{CYAN}[+] Applying Wi-Fi changes to router...{RESET}")
                res = router.set_wifi_settings(new_ssid, new_pass, band=band)
                if res.get("success"):
                    print(f"{BOLD}{GREEN}[OK] Wi-Fi settings successfully updated and applied!{RESET}")
                else:
                    print(f"{RED}[!] Failed to update Wi-Fi: {res.get('error')}{RESET}")

        elif sub == "3":
            print(f"{CYAN}[+] Querying router device table, active wireless associations & firewall...{RESET}")
            devs = router.get_devices_rich()
            if devs:
                print(f"\n{BOLD}{GREEN}=== CONNECTED DEVICES ON ROUTER ({len(devs)}) ==={RESET}")
                print(f"{'#':<3} {'IP Address':<16} {'MAC Address':<19} {'Band':<7} {'Status':<10} {'Priority / Speed':<18} {'Host / Vendor':<20}")
                print("-" * 98)
                for idx, d in enumerate(devs):
                    stat = f"{RED}[BLOCKED]{RESET}" if d.get("blocked") else f"{GREEN}[ONLINE]{RESET}"
                    band_str = d.get("band", "-")
                    if d.get("is_vip"):
                        speed_str = f"{YELLOW}{BOLD}[VIP MAX]{RESET}"
                    elif d.get("is_throttled"):
                        speed_str = f"{YELLOW}[SHAPED]{RESET}"
                    else:
                        speed_str = f"{GREEN}[NORMAL]{RESET}"
                    name = d.get("hostname") or d.get("vendor", "Device")
                    print(f"[{idx+1:<2}] {d.get('ip','-'):<16} {d.get('mac','-'):<19} {band_str:<7} {stat:<19} {speed_str:<27} {name[:20]:<20}")
                print("-" * 98)
            else:
                print(f"{YELLOW}[i] No devices found or router returned empty table.{RESET}")

        elif sub == "4":
            mac = input("Enter MAC address of device to CUT internet (e.g. AA:BB:CC:DD:EE:FF): ").strip()
            ip = input("Enter device IP address (optional, e.g. 192.168.1.74): ").strip()
            if not mac:
                print(f"{RED}[!] MAC address is required.{RESET}")
                continue
            confirm = input(f"Are you sure you want to CUT internet for {mac}? (y/N): ").strip().lower()
            if confirm == "y":
                print(f"{CYAN}[+] Applying router firewall DROP rules...{RESET}")
                res = router.block_device(mac, ip)
                print(f"{GREEN if res.get('success') else RED}[i] {res.get('message')}{RESET}")

        elif sub == "5":
            mac = input("Enter MAC address of device to RESTORE internet: ").strip()
            if not mac:
                print(f"{RED}[!] MAC address is required.{RESET}")
                continue
            print(f"{CYAN}[+] Removing router firewall DROP rules...{RESET}")
            res = router.unblock_device(mac)
            print(f"{GREEN if res.get('success') else RED}[i] {res.get('message')}{RESET}")

        elif sub == "6":
            mac = input("Enter Target Device MAC address for Wake-on-LAN: ").strip()
            if not mac:
                print(f"{RED}[!] MAC address is required.{RESET}")
                continue
            if NonAdbDeviceController:
                ok, msg = NonAdbDeviceController.wake_on_lan(mac)
                print(f"{GREEN if ok else RED}[i] {msg}{RESET}")
            else:
                print(f"{RED}[!] NonAdbDeviceController not loaded.{RESET}")

        elif sub == "7":
            target_ip = input("Enter Target IP address to deep scan: ").strip()
            if not target_ip:
                print(f"{RED}[!] Target IP is required.{RESET}")
                continue
            print(f"{CYAN}[+] Scanning 15 ports on {target_ip}...{RESET}")
            if NonAdbDeviceController:
                open_ports = NonAdbDeviceController.deep_port_scan(target_ip)
                if open_ports:
                    print(f"\n{BOLD}{GREEN}Open Ports on {target_ip}:{RESET}")
                    for p, sname in open_ports:
                        print(f"  • Port {p:<5} -> {sname}")
                else:
                    print(f"{YELLOW}[i] No standard ports open or host unreachable.{RESET}")
            else:
                print(f"{RED}[!] NonAdbDeviceController not loaded.{RESET}")

        elif sub == "8":
            tv_ip = input("Enter Smart TV IP address: ").strip()
            vid_id = input("Enter YouTube Video ID [default: dQw4w9WgXcQ]: ").strip() or "dQw4w9WgXcQ"
            if not tv_ip:
                print(f"{RED}[!] TV IP is required.{RESET}")
                continue
            if NonAdbDeviceController:
                print(f"{CYAN}[+] Sending DIAL launch request to http://{tv_ip}:8008/apps/YouTube...{RESET}")
                ok, msg = NonAdbDeviceController.smart_tv_dial_launch(tv_ip, "YouTube", vid_id)
                print(f"{GREEN if ok else RED}[i] {msg}{RESET}")
            else:
                print(f"{RED}[!] NonAdbDeviceController not loaded.{RESET}")

        elif sub == "9":
            target_ip = input("Enter IP address to ping: ").strip()
            if not target_ip:
                continue
            if NonAdbDeviceController:
                res = NonAdbDeviceController.ping_device(target_ip)
                if res.get("alive"):
                    print(f"{GREEN}[OK] {target_ip} is ALIVE | Latency: {res.get('latency_ms')} ms | Loss: {res.get('packet_loss_pct')}%{RESET}")
                else:
                    print(f"{RED}[!] {target_ip} is UNREACHABLE (100% loss){RESET}")

        elif sub == "10":
            print(f"\n{BOLD}{CYAN}--- WAN PORT FORWARDING (DNAT) ---{RESET}")
            rules = router.get_port_forwards()
            if rules:
                for idx, r in enumerate(rules):
                    print(f"[{idx+1}] {r['name']} | {r['proto'].upper()} | WAN :{r['src_dport']} -> {r['dest_ip']}:{r['dest_port']} (Sec: {r['section']})")
            else:
                print(f"{DIM}No custom port forwarding rules configured.{RESET}")
            act = input("\nOptions: (a) Add Rule, (d) Delete Rule, (Enter) Back: ").strip().lower()
            if act == "a":
                rname = input("Rule Name (e.g. Scrcpy): ").strip() or "CustomRule"
                wp = input("WAN External Port: ").strip()
                lip = input("LAN Internal IP (e.g. 192.168.1.74): ").strip()
                lp = input("LAN Internal Port: ").strip() or wp
                if wp and lip:
                    res = router.add_port_forward(rname, "tcp udp", wp, lip, lp)
                    print(f"{GREEN}[OK] {res.get('message')}{RESET}")
            elif act == "d":
                sec = input("Enter Section ID or Rule # to delete: ").strip()
                if sec.isdigit() and 1 <= int(sec) <= len(rules):
                    sec = rules[int(sec)-1]["section"]
                if sec:
                    res = router.delete_port_forward(sec)
                    print(f"{GREEN}[OK] {res.get('message')}{RESET}")

        elif sub == "11":
            print(f"\n{BOLD}{CYAN}--- STATIC IP DHCP RESERVATIONS ---{RESET}")
            leases = router.get_static_leases()
            if leases:
                for idx, l in enumerate(leases):
                    print(f"[{idx+1}] {l['name']} | MAC: {l['mac']} -> Static IP: {l['ip']} (Sec: {l['section']})")
            else:
                print(f"{DIM}No static DHCP reservations found.{RESET}")
            act = input("\nOptions: (a) Add Static Lease, (d) Delete Lease, (Enter) Back: ").strip().lower()
            if act == "a":
                lname = input("Device Name (e.g. TV): ").strip() or "Client"
                lmac = input("MAC Address: ").strip()
                lip = input("Static IP: ").strip()
                if lmac and lip:
                    res = router.add_static_lease(lname, lmac, lip)
                    print(f"{GREEN}[OK] {res.get('message')}{RESET}")
            elif act == "d":
                sec = input("Enter Section ID or Lease # to delete: ").strip()
                if sec.isdigit() and 1 <= int(sec) <= len(leases):
                    sec = leases[int(sec)-1]["section"]
                if sec:
                    res = router.delete_static_lease(sec)
                    print(f"{GREEN}[OK] {res.get('message')}{RESET}")

        elif sub == "12":
            radios = router.get_wifi_radios()
            print(f"\n{BOLD}{CYAN}--- WI-FI RADIOS & WPS ---{RESET}")
            print(f"2.4 GHz Radio: {'[ENABLED]' if radios.get('radio_24_enabled') else '[DISABLED]'}")
            print(f"5 GHz Radio:   {'[ENABLED]' if radios.get('radio_5_enabled') else '[DISABLED]'}")
            print("1. Toggle 2.4 GHz Radio")
            print("2. Toggle 5 GHz Radio")
            print("3. Trigger WPS Push-Button (2 minutes pairing)")
            ropt = input("Select: ").strip()
            if ropt == "1":
                new_st = not radios.get("radio_24_enabled", True)
                res = router.set_wifi_radio("2.4g", new_st)
                print(f"{GREEN}[OK] {res.get('message')}{RESET}")
            elif ropt == "2":
                new_st = not radios.get("radio_5_enabled", True)
                res = router.set_wifi_radio("5g", new_st)
                print(f"{GREEN}[OK] {res.get('message')}{RESET}")
            elif ropt == "3":
                res = router.trigger_wps()
                print(f"{GREEN}[OK] {res.get('message')}{RESET}")

        elif sub == "13":
            print(f"\n{BOLD}{CYAN}--- ROUTER TELEMETRY ---{RESET}")
            stat = router.get_router_status()
            if stat.get("success"):
                print(f"Uptime:   {BOLD}{stat['uptime_str']}{RESET}")
                print(f"CPU Load: {BOLD}{stat['cpu_load']}{RESET}")
                print(f"RAM:      {BOLD}{stat['mem_used_mb']} MB used / {stat['mem_total_mb']} MB total ({stat['mem_free_mb']} MB free){RESET}")
            reboot_q = input("\nDo you want to reboot the router? (y/N): ").strip().lower()
            if reboot_q == "y":
                res = router.reboot()
                print(f"{GREEN if res.get('success') else RED}[i] {res.get('message', res.get('error'))}{RESET}")

        elif sub == "14":
            print(f"\n{BOLD}{YELLOW}=== VIP DEVICE SPEED ACCELERATION ==={RESET}")
            vip_info = router.get_vip_status()
            if vip_info.get("vip_active"):
                print(f"{YELLOW}★ Current Active VIP:{RESET} {BOLD}{vip_info.get('vip_mac')}{RESET} ({vip_info.get('vip_ip') or 'All IPs'})")
                print(f"  Priority Queue: DSCP Expedited Forwarding (EF) Max Line Speed")
                print(f"  Others Rate Limit: {vip_info.get('throttle_rate', '150/sec')}")
            else:
                print(f"{GREEN}Current Status: Equal Speeds (No VIP Active){RESET}")

            mac = input("\nEnter MAC address of device to give VIP priority: ").strip()
            if not mac:
                print(f"{RED}[!] MAC is required.{RESET}")
                continue
            ip = input("Enter device IP (optional, e.g. 192.168.1.74): ").strip()

            print("\nSelect Speed Throttle Profile for other devices:")
            print("  1. Extreme (50/sec limit for others - 95% bandwidth to VIP)")
            print("  2. Moderate (150/sec limit for others - Recommended)")
            print("  3. Gentle (350/sec limit for others)")
            print("  4. Custom packet rate")
            prof_pick = input("Select profile (1-4) [2]: ").strip() or "2"
            rate = "150/sec"
            if prof_pick == "1":
                rate = "50/sec"
            elif prof_pick == "3":
                rate = "350/sec"
            elif prof_pick == "4":
                rate = input("Enter custom rate limit (e.g. 200/sec): ").strip() or "150/sec"

            print(f"{CYAN}[+] Setting hardware DSCP EF queue for VIP {mac} and shaping other traffic to {rate}...{RESET}")
            res = router.set_vip_priority(mac, ip, rate)
            if res.get("success"):
                print(f"{BOLD}{GREEN}[OK] {res.get('message')}{RESET}")
            else:
                print(f"{RED}[!] Error: {res.get('error')}{RESET}")

        elif sub == "15":
            print(f"\n{BOLD}{CYAN}=== RESET / BALANCE NETWORK SPEEDS ==={RESET}")
            confirm = input("Disable VIP acceleration and restore equal speeds for all devices? (y/N): ").strip().lower()
            if confirm == "y":
                print(f"{CYAN}[+] Removing VIP acceleration & background traffic rules...{RESET}")
                res = router.clear_vip_priority()
                if res.get("success"):
                    print(f"{BOLD}{GREEN}[OK] {res.get('message')}{RESET}")
                else:
                    print(f"{RED}[!] Error: {res.get('error')}{RESET}")

        elif sub == "16":
            print(f"\n{BOLD}{CYAN}=== INDIVIDUAL DEVICE THROTTLING ==={RESET}")
            print("  (t) Throttle / Slow down a specific device")
            print("  (u) Unthrottle / Restore full speed to a throttled device")
            act = input("Select action (t/u/Enter to cancel): ").strip().lower()
            if act == "t":
                mac = input("Enter MAC address to throttle: ").strip()
                if not mac:
                    continue
                ip = input("Enter IP (optional): ").strip()
                rate = input("Enter rate limit [default 100/sec]: ").strip() or "100/sec"
                print(f"{CYAN}[+] Applying rate-limit shaping to {mac}...{RESET}")
                res = router.throttle_device(mac, ip, rate)
                print(f"{GREEN if res.get('success') else RED}[i] {res.get('message')}{RESET}")
            elif act == "u":
                mac = input("Enter MAC address to unthrottle: ").strip()
                if not mac:
                    continue
                print(f"{CYAN}[+] Removing rate-limit rules for {mac}...{RESET}")
                res = router.unthrottle_device(mac)
                print(f"{GREEN if res.get('success') else RED}[i] {res.get('message')}{RESET}")

        elif sub in ("17", "back", "exit", "q"):
            break

def wan_cctv_menu(commander):
    """Works WITHOUT same Wi-Fi and WITHOUT ADB using Sync Code 226462darshil."""
    import ssl
    import urllib.parse
    import webbrowser
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    code = input(f"\nEnter Sync Code [default 226462darshil]: ").strip() or "226462darshil"
    print(f"{CYAN}[+] Syncing devices for '{code}' over WAN (No ADB / Any Wi-Fi)...{RESET}")
    try:
        req = urllib.request.Request(f"https://ntfy.sh/{code}/json?poll=1&since=24h", headers={"User-Agent": "AdbCommander/1.0"})
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"{RED}[!] Sync failed: {e}{RESET}")
        return

    latest = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            evt = json.loads(line)
            if evt.get("event") != "message":
                continue
            msg = json.loads(evt.get("message", "{}"))
            if "pin" not in msg:
                continue
            dev = msg.get("device") or "Phone Cam"
            loc = msg.get("local_url") or ""
            key = f"{dev}|{loc}"
            ts = msg.get("ts") or evt.get("time", 0)
            if key not in latest or ts >= latest[key]["ts"]:
                latest[key] = {
                    "device": dev,
                    "local_url": loc,
                    "wan_url": msg.get("wan_url") or "",
                    "pin": str(msg.get("pin", "")),
                    "ts": ts,
                }
        except Exception:
            continue

    devs = list(latest.values())
    if not devs:
        print(f"{YELLOW}[i] No active phones found for '{code}' in the last 24h.{RESET}")
        return

    print(f"\n{BOLD}{CYAN}=== DISCOVERED PHONES (NO ADB / ANY WI-FI) ==={RESET}")
    for i, d in enumerate(devs, 1):
        print(f" [{i}] {BOLD}{d['device']}{RESET} | PIN: {GREEN}{d['pin']}{RESET}")
        print(f"     WAN: {d['wan_url'] or 'N/A'} | Local: {d['local_url'] or 'N/A'}")

    sel = input("\nSelect device number to control (or Enter to cancel): ").strip()
    if not sel.isdigit() or not (1 <= int(sel) <= len(devs)):
        return
    d = devs[int(sel) - 1]
    base_url = (d["wan_url"] or d["local_url"]).rstrip("/")
    pin = d["pin"]

    def call_dev(path):
        sep = "&" if "?" in path else "?"
        u = f"{base_url}{path}{sep}pin={urllib.parse.quote(pin)}" if pin else f"{base_url}{path}"
        r = urllib.request.Request(u, headers={"User-Agent": "AdbCommander/1.0", "bypass-tunnel-reminder": "true", "Cookie": f"cctv_pin={pin}"})
        with urllib.request.urlopen(r, timeout=10, context=ctx) as resp:
            return resp.read()

    while True:
        print(f"\n{BOLD}{MAGENTA}=== REMOTE CONTROL: {d['device']} (PIN: {pin}) ==={RESET}")
        print(f"{DIM}URL:{RESET} {base_url}")
        print(" 1. Open Live Video + Fast Mic in PC Admin Dashboard")
        print(" 2. Switch Camera (Back / Front)")
        print(" 3. Toggle Flashlight")
        print(" 4. Enable Remote WAN Mode")
        print(" 5. Disable Remote WAN Mode")
        print(" 6. Allow Background / Screen-Off Permission")
        print(" 7. Check Permissions & Status")
        print(" 8. Take Snapshot (Save to pulled_files)")
        print(" 9. Back")
        sub = input("Select option (1-9): ").strip()
        try:
            if sub == "1":
                admin_srv = r"C:\Users\darsh\.gemini\antigravity\scratch\HomeCctvAdmin\server.py"
                if os.path.isfile(admin_srv):
                    try:
                        urllib.request.urlopen("http://127.0.0.1:9090/api/cameras", timeout=1)
                    except Exception:
                        subprocess.Popen([sys.executable, admin_srv], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        time.sleep(1.0)
                    webbrowser.open("http://127.0.0.1:9090")
                else:
                    webbrowser.open(f"{base_url}/?pin={pin}")
            elif sub == "2":
                print(GREEN + call_dev("/api/switch").decode("utf-8", "replace") + RESET)
            elif sub == "3":
                print(GREEN + call_dev("/api/torch").decode("utf-8", "replace") + RESET)
            elif sub == "4":
                print(GREEN + call_dev("/api/wan?enable=1").decode("utf-8", "replace") + RESET)
            elif sub == "5":
                print(YELLOW + call_dev("/api/wan?enable=0").decode("utf-8", "replace") + RESET)
            elif sub == "6":
                print(GREEN + call_dev("/api/battery").decode("utf-8", "replace") + RESET)
            elif sub == "7":
                print(CYAN + call_dev("/api/status").decode("utf-8", "replace") + RESET)
            elif sub == "8":
                img = call_dev("/shot.jpg")
                out_f = os.path.join(PULLED_DIR, f"wan_snap_{int(time.time())}.jpg")
                with open(out_f, "wb") as f:
                    f.write(img)
                print(f"{GREEN}[OK] Snapshot saved to: {out_f}{RESET}")
            elif sub in ("9", "back", "q", "exit"):
                break
        except Exception as e:
            print(f"{RED}[!] Error: {e}{RESET}")


# ==============================================================================
# Interactive Menu
# ==============================================================================
def interactive_menu():
    commander = AdbCommander()

    while True:
        devices = commander.list_devices()
        connected = any(d['id'] == commander.target and d['state'] == 'device' for d in devices)
        status_color = GREEN if connected else RED
        status_text = "CONNECTED" if connected else "OFFLINE / DISCONNECTED"

        print(f"\n{BOLD}{CYAN}======================================================================{RESET}")
        print(f"{BOLD}{CYAN}                 ★ ADB COMMANDER PRO & SURVEILLANCE ★{RESET}")
        print(f"{DIM}Target:{RESET} {BOLD}{commander.target}{RESET} [{status_color}{status_text}{RESET}]  |  {DIM}Platform:{RESET} {sys.platform}")
        print(f"{BOLD}{CYAN}======================================================================{RESET}")
        print(f" {BOLD}1.{RESET} {CYAN}Scan & Select Devices{RESET} (List Wired USB & Wireless)")
        print(f" {BOLD}2.{RESET} {GREEN}Connect Wireless Device{RESET} [connect <IP>:<PORT>]")
        print(f" {BOLD}3.{RESET} {YELLOW}Disconnect Device{RESET}")
        print(f" {BOLD}4.{RESET} {GREEN}{BOLD}★ UNLOCK WIRELESS TCP/IP (Wire -> Wireless) ★{RESET}")
        print(f" {BOLD}5.{RESET} {CYAN}Lock Specific Port (5555){RESET}")
        print(f" {BOLD}6.{RESET} {CYAN}Lock Wireless Debugging Always ON{RESET}")
        print(f" {BOLD}7.{RESET} {CYAN}Auto-Trust Client Device (Push RSA Keys){RESET}")
        print(f" {BOLD}8.{RESET} {BOLD}{YELLOW}★ LAUNCH LIVE KEYBOARD REMOTE (D-Pad & Swipes) ★{RESET}")
        print(f" {BOLD}9.{RESET} {MAGENTA}{BOLD}📹 CAMERA & CCTV SURVEILLANCE MENU ★{RESET}")
        print(f"{BOLD}10.{RESET} {YELLOW}{BOLD}🔊 SPEAKER & SOUND EFFECTS DECK ★{RESET}")
        print(f"{BOLD}11.{RESET} {CYAN}{BOLD}📁 FILE MANAGER & PULL FILES ★{RESET}")
        print(f"{BOLD}12.{RESET} {GREEN}{BOLD}🔍 SCAN LOCAL WI-FI DEVICES (No Password Needed!) ★{RESET}")
        print(f"{BOLD}13.{RESET} {MAGENTA}{BOLD}📡 UNIVERSAL SUPER ROUTER & WI-FI MANAGER ★{RESET}")
        print(f"{BOLD}14.{RESET} {GREEN}Sideload APK to Target{RESET}")
        print(f"{BOLD}15.{RESET} {CYAN}Launch Scrcpy Mirror (Screen + Audio on Both TV & Phone){RESET}")
        print(f"{BOLD}16.{RESET} {MAGENTA}{BOLD}🎙️ LIVE VOICE SURVEILLANCE (Real-Time Mic Stream) ★{RESET}")
        print(f"{BOLD}17.{RESET} {CYAN}Capture Screen Scrap (PNG Snapshot){RESET}")
        print(f"{BOLD}18.{RESET} {DIM}ADB Shell Command Prompt{RESET}")
        print(f"{BOLD}19.{RESET} {CYAN}Ask Gemini AI Assistant{RESET}")
        print(f"{BOLD}20.{RESET} {MAGENTA}{BOLD}🌐 WAN / NO-ADB CCTV & DEVICE HUB (Code: 226462darshil) ★{RESET}")
        print(f"{BOLD}21.{RESET} {RED}Exit{RESET}")
        print(f"{BOLD}{CYAN}----------------------------------------------------------------------{RESET}")

        try:
            choice = input(f"{BOLD}Select an option (1-21) or command: {RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break

        if not choice:
            continue

        parts = choice.split()
        cmd = parts[0].lower()

        if cmd in ("1", "scan", "devices"):
            devs = commander.list_devices()
            print(f"\n{CYAN}Connected Devices:{RESET}")
            if not devs:
                print(f"  {YELLOW}No devices detected.{RESET}")
            else:
                for idx, d in enumerate(devs):
                    active_marker = f"{GREEN}*ACTIVE*{RESET}" if d['id'] == commander.target else ""
                    print(f"  [{idx+1}] {BOLD}{d['id']}{RESET} ({d['type']}) - {d['state']} {d['info']} {active_marker}")
                sel = input(f"\nEnter number to set active target (or Enter to keep {commander.target}): ").strip()
                if sel.isdigit() and 1 <= int(sel) <= len(devs):
                    commander.set_target(devs[int(sel)-1]['id'])
                    print(f"{GREEN}[OK] Active target set to {commander.target}{RESET}")

        elif cmd in ("2", "connect"):
            target_ip = parts[1] if len(parts) > 1 else input(f"Enter target IP (or press Enter for {commander.target}): ").strip()
            if not target_ip:
                target_ip = commander.target
            ok, out = commander.connect(target_ip)
            print(f"{GREEN if ok else RED}[i] {out}{RESET}")

        elif cmd in ("3", "disconnect"):
            ok, out = commander.disconnect()
            print(f"{YELLOW}[i] {out}{RESET}")

        elif cmd in ("4", "unlock", "unlock-tcpip", "tcpip"):
            port = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5555
            commander.unlock_tcpip(port)

        elif cmd in ("5", "lock-port"):
            port = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5555
            commander.lock_port(port)

        elif cmd in ("6", "lock-wireless"):
            commander.lock_wireless_always()

        elif cmd in ("7", "auto-trust", "trust"):
            commander.auto_trust()

        elif cmd in ("8", "remote"):
            run_interactive_remote(commander)

        elif cmd in ("9", "cctv", "camera"):
            print(f"\n{BOLD}{MAGENTA}=== CAMERA & CCTV SURVEILLANCE MENU ==={RESET}")
            print(" 1. Launch Back Camera Live CCTV (with Mic Audio)")
            print(" 2. Launch Front Camera Live CCTV (with Mic Audio)")
            print(" 3. 🕵️ Sensor Stealth CCTV (Camera Stream + Screen Dark)")
            print(" 4. 🕶 True Display Stealth CCTV (Phone Screen 100% OFF + Viewfinder Live)")
            print(" 5. Record Live CCTV Video to File (.mp4)")
            print(" 6. Open Native Camera App (Photo Mode)")
            print(" 7. Open Native Camera App (Video Mode)")
            print(" 8. Take Photo Shutter Snap")
            print(" 9. Record Live Screen Video (15s)")
            print("10. 🎙️ Live Voice Surveillance (Real-Time Mic Stream - Audio Only)")
            sub = input("Select Camera/CCTV option (1-10): ").strip()
            if sub == "1":
                commander.launch_cctv(facing="back")
            elif sub == "2":
                commander.launch_cctv(facing="front")
            elif sub == "3":
                commander.launch_cctv(facing="back", stealth=True, mode="sensor")
            elif sub == "4":
                commander.launch_cctv(facing="back", stealth=True, mode="display_stealth")
            elif sub == "5":
                commander.launch_cctv(facing="back", record=True)
            elif sub == "6":
                commander.open_camera(mode="photo")
            elif sub == "7":
                commander.open_camera(mode="video")
            elif sub == "8":
                commander.snap_photo()
            elif sub == "9":
                commander.record_live_screen(duration=15)
            elif sub == "10":
                commander.launch_voice_surveillance()

        elif cmd in ("10", "sound", "speaker", "audio"):
            print(f"\n{BOLD}{YELLOW}=== SPEAKER & SOUND EFFECTS DECK ==={RESET}")
            print(" 1. 🚨 Play Loud Police Siren (MAX Volume)")
            print(" 2. ⏰ Play Piercing Alarm Buzzer (MAX Volume)")
            print(" 3. 🔔 Play Beep Alert Chime (MAX Volume)")
            print(" 4. 🔊 Play Sonar Ping (MAX Volume)")
            print(" 5. 🎵 Play Device System Ringtone")
            print(" 6. 📁 Play Custom Audio File from PC")
            print(" 7. 🔊 Boost Volume to 100% MAX")
            print(" 8. ⏹ Stop All Audio Playback")
            sub = input("Select Sound option (1-8): ").strip()
            if sub == "1":
                commander.play_sound("siren")
            elif sub == "2":
                commander.play_sound("alarm")
            elif sub == "3":
                commander.play_sound("beep")
            elif sub == "4":
                commander.play_sound("sonar")
            elif sub == "5":
                commander.play_sound("ringtone")
            elif sub == "6":
                cpath = input("Enter path to custom audio file (.mp3 / .wav): ").strip().strip('"')
                if os.path.isfile(cpath):
                    commander.play_sound(cpath)
                else:
                    print(f"{RED}[!] File not found: {cpath}{RESET}")
            elif sub == "7":
                commander.set_speaker_volume(15)
            elif sub == "8":
                commander.stop_audio()

        elif cmd in ("11", "files", "pull"):
            print(f"\n{BOLD}{CYAN}=== FILE MANAGER & PULL FILES ==={RESET}")
            print(" 1. 📸 Pull Latest Photo / Video (1-Click)")
            print(" 2. 📁 Browse and Pull from /sdcard/")
            print(" 3. 📥 Pull all files from /sdcard/Download/")
            print(" 4. 📝 Pull custom remote file path")
            sub = input("Select File option (1-4): ").strip()
            if sub == "1":
                commander.pull_latest_photo()
            elif sub == "2":
                rpath = input("Enter remote directory (default /sdcard/): ").strip() or "/sdcard/"
                print(commander.list_remote_files(rpath))
                pick = input("\nEnter exact file name to pull (or Enter to cancel): ").strip()
                if pick:
                    commander.pull_file(os.path.join(rpath, pick))
            elif sub == "3":
                commander.pull_file("/sdcard/Download/")
            elif sub == "4":
                rf = input("Enter remote file path (e.g. /sdcard/DCIM/Camera/photo.jpg): ").strip()
                if rf:
                    commander.pull_file(rf)

        elif cmd in ("12", "netscan", "scan-network", "devices-wifi"):
            scan_network_menu(commander)

        elif cmd in ("13", "router", "wifi-manager"):
            router_manager_menu()

        elif cmd in ("14", "sideload"):
            apk_path = parts[1] if len(parts) > 1 else input("Enter APK file path (or drag and drop): ").strip().strip('"')
            commander.sideload_apk(apk_path)

        elif cmd in ("15", "scrcpy", "mirror"):
            commander.launch_scrcpy()

        elif cmd in ("16", "listen", "voice", "mic", "surveillance"):
            commander.launch_voice_surveillance()

        elif cmd in ("17", "scrap", "screenshot"):
            out_file = parts[1] if len(parts) > 1 else os.path.join(DOWNLOADS_DIR, "screen_scrap.png")
            commander.capture_screen_scrap(out_file)

        elif cmd in ("18", "shell"):
            if len(parts) > 1:
                cmd_str = " ".join(parts[1:])
                print(commander.shell(cmd_str))
            else:
                print(f"{CYAN}Entering interactive ADB shell for {commander.target} (type 'exit' to return)...{RESET}")
                while True:
                    try:
                        sh_cmd = input(f"{commander.target} $ ").strip()
                        if sh_cmd.lower() in ("exit", "quit"):
                            break
                        if sh_cmd:
                            print(commander.shell(sh_cmd))
                    except (KeyboardInterrupt, EOFError):
                        break

        elif cmd in ("19", "gemini", "ask"):
            q = " ".join(parts[1:]) if len(parts) > 1 else input("Ask Gemini AI: ").strip()
            if q:
                print(f"\n{CYAN}[Thinking with Gemini...]{RESET}")
                ans = ask_gemini(q, commander.config)
                print(f"\n{GREEN}{ans}{RESET}\n")

        elif cmd in ("20", "wan", "cctv-wan", "no-adb"):
            wan_cctv_menu(commander)

        elif cmd in ("21", "exit", "quit", "q"):
            print("Exiting ADB Commander Pro.")
            break
        else:
            print(commander.shell(choice))

# ==============================================================================
# CLI Entrypoint
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="ADB Commander Pro & Surveillance")
    parser.add_argument("action", nargs="?", default="menu", help="Action: menu, cctv, camera, sound, pull, latest-photo, unlock-tcpip, lock-port, lock-wireless, auto-trust, netscan, router, sideload, remote, scrcpy, listen, scrap, shell, ask")
    parser.add_argument("args", nargs="*", help="Arguments for the selected action")
    parser.add_argument("--target", "-s", help="Target device (IP:port or serial)")
    
    args = parser.parse_args()
    commander = AdbCommander(target=args.target)

    action = args.action.lower()
    if action == "menu":
        interactive_menu()
    elif action in ("netscan", "scan-network", "devices-wifi"):
        scan_network_menu(commander)
    elif action in ("router", "wifi-manager"):
        router_manager_menu()
    elif action in ("cctv", "surveillance"):
        facing = args.args[0] if args.args else "back"
        stealth = "--stealth" in args.args
        mode = "display_stealth" if "--display-stealth" in args.args else "sensor"
        record = "--record" in args.args
        commander.launch_cctv(facing=facing, stealth=stealth, record=record, mode=mode)
    elif action in ("camera", "open-camera"):
        mode = args.args[0] if args.args else "photo"
        commander.open_camera(mode)
    elif action in ("snap", "photo"):
        commander.snap_photo()
    elif action in ("sound", "play-sound"):
        snd = args.args[0] if args.args else "siren"
        commander.play_sound(snd)
    elif action in ("stop-audio", "stop-sound"):
        commander.stop_audio()
    elif action in ("pull",):
        if args.args:
            commander.pull_file(args.args[0])
        else:
            commander.pull_latest_photo()
    elif action in ("latest-photo", "photo-pull"):
        commander.pull_latest_photo()
    elif action in ("unlock-tcpip", "unlock"):
        port = int(args.args[0]) if args.args and args.args[0].isdigit() else 5555
        commander.unlock_tcpip(port)
    elif action in ("lock-port", "port"):
        port = int(args.args[0]) if args.args and args.args[0].isdigit() else 5555
        commander.lock_port(port)
    elif action in ("lock-wireless", "lock-wifi"):
        commander.lock_wireless_always()
    elif action in ("auto-trust", "trust"):
        commander.auto_trust()
    elif action in ("remote",):
        run_interactive_remote(commander)
    elif action in ("sideload", "install"):
        if args.args:
            commander.sideload_apk(args.args[0])
        else:
            print("Usage: python adb_commander.py sideload <path_to_apk>")
    elif action in ("scrcpy", "mirror"):
        commander.launch_scrcpy()
    elif action in ("wan", "cctv-wan", "no-adb"):
        wan_cctv_menu(commander)
    elif action in ("listen", "voice", "voice-surveillance", "mic"):
        commander.launch_voice_surveillance()
    elif action in ("scrap", "screenshot"):
        out_f = args.args[0] if args.args else "screen_scrap.png"
        commander.capture_screen_scrap(out_f)
    elif action in ("shell",):
        cmd = " ".join(args.args)
        print(commander.shell(cmd))
    elif action in ("ask", "gemini"):
        prompt = " ".join(args.args)
        print(ask_gemini(prompt, commander.config))
    else:
        interactive_menu()

if __name__ == "__main__":
    main()
