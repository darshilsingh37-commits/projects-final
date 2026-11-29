import os
import sys
import json
import time
import socket
import shutil
import threading
import subprocess
import urllib.request
import urllib.error
from tkinter import filedialog, messagebox, simpledialog
import customtkinter as ctk
from router_manager import NetworkScanner, UniversalRouterManager, NonAdbDeviceController, lookup_vendor

# ==============================================================================
# Paths & Configuration
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
APK_DIR = os.path.join(BASE_DIR, "apk")
WALLPAPERS_DIR = os.path.join(BASE_DIR, "wallpapers")
SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")
PULLED_DIR = os.path.join(BASE_DIR, "pulled_files")
os.makedirs(PULLED_DIR, exist_ok=True)
DOWNLOADS_DIR = os.path.join(os.path.expanduser("~"), "Downloads")

# Locate ADB
ADB_CANDIDATES = [
    r"C:\Users\darsh\AppData\Local\Android\Sdk\platform-tools\adb.exe",
    r"C:\Users\darsh\Downloads\scrcpy-win64-v4.1\adb.exe",
    "adb.exe"
]
ADB_PATH = None
for c in ADB_CANDIDATES:
    if os.path.isfile(c):
        ADB_PATH = c
        break
if not ADB_PATH:
    ADB_PATH = "adb.exe"

# Locate Scrcpy
SCRCPY_PATH = r"C:\Users\darsh\Downloads\scrcpy-win64-v4.1\scrcpy.exe"

# Curated Android TV Sideload Catalog
SIDELOAD_CATALOG = [
    {
        "title": "SmartTube Stable",
        "desc": "Ad-free YouTube client for Android TV with 4K HDR, SponsorBlock & casting",
        "url": "https://github.com/yuliskov/SmartTube/releases/download/latest/smarttube_stable.apk",
        "filename": "smarttube_stable.apk",
        "icon": "📺"
    },
    {
        "title": "SmartTube Beta",
        "desc": "Daily cutting-edge builds and new features for SmartTube",
        "url": "https://github.com/yuliskov/SmartTube/releases/download/latest/smarttube_beta.apk",
        "filename": "smarttube_beta.apk",
        "icon": "🧪"
    },
    {
        "title": "VLC for Android TV",
        "desc": "All-format video/audio player with network share streaming (SMB/UPnP) and subtitles",
        "url": "https://get.videolan.org/vlc-android/3.5.4/VLC-Android-3.5.4-armeabi-v7a.apk",
        "filename": "VLC-Android-TV.apk",
        "icon": "🎬"
    },
    {
        "title": "Kodi Media Center",
        "desc": "Ultimate home theater entertainment hub for TV series, movies, and add-ons",
        "url": "https://mirrors.kodi.tv/releases/android/arm/kodi-21.2-Omega-armeabi-v7a.apk",
        "filename": "kodi-omega.apk",
        "icon": "🍿"
    },
    {
        "title": "Deadshot.io FPS Game",
        "desc": "Fullscreen first-person shooter with true WASD & Mouse pointer lock aiming",
        "url": "local:Deadshot.apk",
        "filename": "Deadshot.apk",
        "icon": "🎯"
    }
]

# Load or initialize config
DEFAULT_CONFIG = {
    "tv_ip": "192.168.1.177",
    "tv_port": 5555,
    "router_ip": "192.168.1.1",
    "router_user": "admin",
    "router_pass": "Darshil@123",
    "passcode": "226462",
    "private_dns": "dns.adguard-dns.com",
    "gemini_api_key": os.environ.get("GEMINI_API_KEY", ""),
    "gemini_model": "gemini-2.5-flash",
    "bloat_packages": [
        "com.mitv.milinkservice", "com.miui.tv.analytics", "com.xiaomi.statistic",
        "com.google.android.feedback", "com.google.android.tv.bugreportsender",
        "com.mitv.tvhome.atv", "com.mitv.tvhome.michannel", "com.mitv.tvhome.oemtab",
        "com.xm.webcontent", "co.sensara.tv.mitv", "co.sensara.tv.mitv.res",
        "android.autoinstalls.config.xiaomi.amelie", "android.autoinstalls.config.xioami.dangal",
        "com.xiaomi.mimusic2", "com.google.android.play.games", "com.google.android.videos",
        "com.mitv.gallery", "com.google.android.katniss", "com.google.android.speech.pumpkin"
    ],
    "stock_launcher_package": "com.google.android.tvlauncher",
    "stock_launcher_activity": "com.google.android.tvlauncher/.MainActivity",
    "smooth_launcher_package": "com.gathin.tvhome",
    "smooth_launcher_activity": "com.gathin.tvhome/.MainActivity",
    "devlock_package": "com.antigravity.devlock",
    "devlock_service": "com.antigravity.devlock/.DevLockAccessibilityService"
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                DEFAULT_CONFIG.update(data)
        except Exception:
            pass
    return DEFAULT_CONFIG

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        print(f"Error saving config: {e}")

# ==============================================================================
# ADB Bridge
# ==============================================================================
class AdbBridge:
    def __init__(self, ip, port):
        self.ip = ip
        self.port = int(port)

    @property
    def target(self):
        return f"{self.ip}:{self.port}"

    def run_cmd(self, args, timeout=10):
        cmd = [ADB_PATH, "-s", self.target] + args
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                timeout=timeout
            )
            return res.returncode == 0, res.stdout.strip(), res.stderr.strip()
        except subprocess.TimeoutExpired:
            return False, "", "Command timed out"
        except Exception as e:
            return False, "", str(e)

    def connect(self):
        cmd = [ADB_PATH, "connect", self.target]
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                timeout=6
            )
            out = (res.stdout + " " + res.stderr).lower()
            return "connected" in out or "already connected" in out
        except Exception:
            return False

    def disconnect(self):
        cmd = [ADB_PATH, "disconnect", self.target]
        subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )

    def is_connected(self):
        cmd = [ADB_PATH, "devices"]
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                timeout=3
            )
            for line in res.stdout.splitlines():
                if self.ip in line and "device" in line and "offline" not in line:
                    return True
            return False
        except Exception:
            return False

    def shell(self, cmd_str, timeout=15):
        return self.run_cmd(["shell", cmd_str], timeout=timeout)

    def keyevent(self, keycode):
        return self.shell(f"input keyevent {keycode}")

    def text(self, msg):
        escaped = msg.replace(" ", "%s").replace("&", "\\&").replace("'", "\\'")
        return self.shell(f"input text '{escaped}'")

    def push(self, local_path, remote_path):
        return self.run_cmd(["push", local_path, remote_path], timeout=60)

    def pull(self, remote_path, local_path):
        return self.run_cmd(["pull", remote_path, local_path], timeout=60)

    def install_apk(self, local_apk):
        return self.run_cmd(["install", "-r", "-g", local_apk], timeout=90)

    def list_dir(self, remote_path="/sdcard/"):
        ok, out, _ = self.shell(f"ls -la '{remote_path}'")
        items = []
        if ok and out:
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 8 and parts[0] not in ["total", "ls:"]:
                    is_dir = parts[0].startswith('d')
                    name = " ".join(parts[7:])
                    if name not in [".", ".."]:
                        size = parts[4] if not is_dir else "DIR"
                        items.append({"name": name, "is_dir": is_dir, "size": size})
        return items

    def get_device_info(self):
        ok, brand, _ = self.shell("getprop ro.product.brand")
        ok, model, _ = self.shell("getprop ro.product.model")
        ok, android, _ = self.shell("getprop ro.build.version.release")
        if brand and model:
            return f"{brand.upper()} {model} (Android {android})"
        return "Android TV"

# ==============================================================================
# Gemini Client
# ==============================================================================
class GeminiClient:
    def __init__(self, api_key, model="gemini-2.5-flash"):
        self.api_key = api_key
        self.model = model

    def query(self, prompt, context=""):
        if not self.api_key:
            return "Please enter your Gemini API Key in the settings at the top of this tab to use AI assistance."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        
        system_inst = (
            "You are an expert Android TV assistant built inside 'TV Commander Pro'. "
            "You help users manage, debloat, troubleshoot, and automate their TV. "
            "Keep answers concise and clear. Whenever you recommend an ADB command, "
            "format it clearly in backticks like `adb shell ...` or `shell ...` so it can be executed."
        )
        
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": f"Context: {context}\n\nUser Question: {prompt}" if context else prompt}
                    ]
                }
            ],
            "systemInstruction": {
                "parts": [{"text": system_inst}]
            }
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
                candidates = res_data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "No response generated.")
            return "No response from Gemini API."
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            return f"Gemini API Error ({e.code}): {err_body}"
        except Exception as e:
            return f"Connection error: {str(e)}"

# ==============================================================================
# Modern GUI (CustomTkinter)
# ==============================================================================
class TVCommanderApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.adb = AdbBridge(self.config["tv_ip"], self.config["tv_port"])
        self.gemini = GeminiClient(self.config["gemini_api_key"], self.config.get("gemini_model", "gemini-2.5-flash"))
        
        # Scrcpy process handle
        self.scrcpy_proc = None

        # Window setup
        self.title("TV Commander Pro — Android TV Deck & Manager")
        self.geometry("1140x820")
        self.minsize(1000, 720)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.setup_ui()
        self.start_monitoring_thread()

    def setup_ui(self):
        # 1. Top Header & Connection Bar
        header = ctk.CTkFrame(self, height=65, corner_radius=10, fg_color="#181E29")
        header.pack(fill="x", padx=14, pady=(12, 6))

        title_lbl = ctk.CTkLabel(
            header,
            text="⚡ TV COMMANDER PRO",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00E676"
        )
        title_lbl.pack(side="left", padx=16)

        self.status_badge = ctk.CTkLabel(
            header,
            text="🔴 DISCONNECTED",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#FF5252",
            fg_color="#2A1B20",
            corner_radius=8,
            padx=10,
            pady=4
        )
        self.status_badge.pack(side="left", padx=10)

        # IP and Port Entry
        ip_lbl = ctk.CTkLabel(header, text="IP:", font=ctk.CTkFont(size=13))
        ip_lbl.pack(side="left", padx=(15, 4))
        
        self.entry_ip = ctk.CTkEntry(header, width=135, font=ctk.CTkFont(size=13))
        self.entry_ip.insert(0, self.config["tv_ip"])
        self.entry_ip.pack(side="left", padx=4)

        port_lbl = ctk.CTkLabel(header, text="Port:", font=ctk.CTkFont(size=13))
        port_lbl.pack(side="left", padx=(10, 4))

        self.entry_port = ctk.CTkEntry(header, width=65, font=ctk.CTkFont(size=13))
        self.entry_port.insert(0, str(self.config["tv_port"]))
        self.entry_port.pack(side="left", padx=4)

        # Connection Buttons
        btn_connect = ctk.CTkButton(
            header, text="⚡ Connect", width=90, fg_color="#00C853", hover_color="#00E676",
            command=self.on_connect_clicked
        )
        btn_connect.pack(side="left", padx=6)

        btn_disconnect = ctk.CTkButton(
            header, text="Disconnect", width=90, fg_color="#37474F", hover_color="#455A64",
            command=self.on_disconnect_clicked
        )
        btn_disconnect.pack(side="left", padx=4)

        btn_scan = ctk.CTkButton(
            header, text="🔍 Scan IP", width=85, fg_color="#1E88E5", hover_color="#2196F3",
            command=self.on_scan_clicked
        )
        btn_scan.pack(side="left", padx=4)

        self.lbl_device_model = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=12), text_color="#90A4AE")
        self.lbl_device_model.pack(side="right", padx=16)

        # 2. Tab Navigation
        self.tabview = ctk.CTkTabview(self, corner_radius=10, fg_color="#141923")
        self.tabview.pack(fill="both", expand=True, padx=14, pady=6)

        self.tab_remote = self.tabview.add("📺 Live View & Remote")
        self.tab_cctv = self.tabview.add("📹 Camera & CCTV")
        self.tab_network = self.tabview.add("🌐 Wi-Fi & Router")
        self.tab_speaker = self.tabview.add("🔊 Speaker & Sound")
        self.tab_profiles = self.tabview.add("🎨 Layout & Wallpapers")
        self.tab_devlock = self.tabview.add("🔒 Dev Lock (Pass: 226462)")
        self.tab_sideload = self.tabview.add("⚡ Sideload Hub")
        self.tab_files = self.tabview.add("📁 File Manager")
        self.tab_apps = self.tabview.add("📱 Apps & Games")
        self.tab_cmd = self.tabview.add("💻 ADB Terminal")
        self.tab_gemini = self.tabview.add("🤖 Gemini AI")

        # Setup individual tabs
        self.setup_tab_remote()
        self.setup_tab_cctv()
        self.setup_tab_network()
        self.setup_tab_speaker()
        self.setup_tab_profiles()
        self.setup_tab_devlock()
        self.setup_tab_sideload()
        self.setup_tab_files()
        self.setup_tab_apps()
        self.setup_tab_cmd()
        self.setup_tab_gemini()

    # --------------------------------------------------------------------------
    # Tab 1: Live View (Scrcpy) & Remote D-Pad
    # --------------------------------------------------------------------------
    def setup_tab_remote(self):
        container = ctk.CTkFrame(self.tab_remote, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # Left Column: Scrcpy Launcher
        left_col = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10, width=420)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=0)

        ctk.CTkLabel(
            left_col, text="📺 Screen Mirroring (Scrcpy)", font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#00E676"
        ).pack(anchor="w", padx=20, pady=(18, 8))

        ctk.CTkLabel(
            left_col, text="Stream and control your TV in real-time with zero lag.",
            font=ctk.CTkFont(size=13), text_color="#90A4AE"
        ).pack(anchor="w", padx=20, pady=(0, 14))

        # Scrcpy Options
        self.var_fullscreen = ctk.BooleanVar(value=False)
        self.var_ontop = ctk.BooleanVar(value=True)
        self.var_stayawake = ctk.BooleanVar(value=True)
        self.var_nocontrol = ctk.BooleanVar(value=False)

        ctk.CTkCheckBox(left_col, text="Always on Top", variable=self.var_ontop).pack(anchor="w", padx=24, pady=5)
        ctk.CTkCheckBox(left_col, text="Stay Awake while mirroring", variable=self.var_stayawake).pack(anchor="w", padx=24, pady=5)
        ctk.CTkCheckBox(left_col, text="Fullscreen Mode", variable=self.var_fullscreen).pack(anchor="w", padx=24, pady=5)
        ctk.CTkCheckBox(left_col, text="View-Only Mode (Disable mouse/key clicks)", variable=self.var_nocontrol).pack(anchor="w", padx=24, pady=5)

        btn_scrcpy = ctk.CTkButton(
            left_col, text="🚀 LAUNCH LIVE VIEW (SCRCPY)", font=ctk.CTkFont(size=14, weight="bold"),
            height=46, fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            command=self.launch_scrcpy
        )
        btn_scrcpy.pack(fill="x", padx=24, pady=(20, 10))

        btn_kill_scrcpy = ctk.CTkButton(
            left_col, text="Stop Mirroring", height=34, fg_color="#37474F", hover_color="#455A64",
            command=self.stop_scrcpy
        )
        btn_kill_scrcpy.pack(fill="x", padx=24, pady=(0, 10))

        # Direct text injection
        ctk.CTkLabel(left_col, text="⌨️ Send Text / Search Query to TV:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(18, 6))
        self.entry_text_input = ctk.CTkEntry(left_col, placeholder_text="Type text here and hit send...")
        self.entry_text_input.pack(fill="x", padx=24, pady=(0, 8))
        self.entry_text_input.bind("<Return>", lambda e: self.send_text_to_tv())

        btn_send_text = ctk.CTkButton(left_col, text="Send Text to TV", height=32, command=self.send_text_to_tv)
        btn_send_text.pack(anchor="e", padx=24, pady=(0, 10))

        # Right Column: Virtual D-Pad & TV Remote
        right_col = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10, width=420)
        right_col.pack(side="right", fill="both", expand=True, padx=(8, 0), pady=0)

        ctk.CTkLabel(
            right_col, text="🎮 Virtual TV Remote", font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#00E676"
        ).pack(anchor="w", padx=20, pady=(18, 14))

        # D-pad Grid
        dpad_frame = ctk.CTkFrame(right_col, fg_color="transparent")
        dpad_frame.pack(pady=10)

        ctk.CTkButton(dpad_frame, text="▲ UP", width=80, height=48, command=lambda: self.send_key(19)).grid(row=0, column=1, padx=4, pady=4)
        ctk.CTkButton(dpad_frame, text="◀ LEFT", width=80, height=48, command=lambda: self.send_key(21)).grid(row=1, column=0, padx=4, pady=4)
        ctk.CTkButton(dpad_frame, text="● OK", width=80, height=48, fg_color="#00C853", hover_color="#00E676", text_color="#000000", command=lambda: self.send_key(23)).grid(row=1, column=1, padx=4, pady=4)
        ctk.CTkButton(dpad_frame, text="▶ RIGHT", width=80, height=48, command=lambda: self.send_key(22)).grid(row=1, column=2, padx=4, pady=4)
        ctk.CTkButton(dpad_frame, text="▼ DOWN", width=80, height=48, command=lambda: self.send_key(20)).grid(row=2, column=1, padx=4, pady=4)

        # System Buttons
        sys_frame = ctk.CTkFrame(right_col, fg_color="transparent")
        sys_frame.pack(fill="x", padx=30, pady=12)

        ctk.CTkButton(sys_frame, text="↩ BACK", width=75, height=38, fg_color="#455A64", command=lambda: self.send_key(4)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(sys_frame, text="🏠 HOME", width=75, height=38, fg_color="#1E88E5", command=lambda: self.send_key(3)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(sys_frame, text="☰ MENU", width=75, height=38, fg_color="#455A64", command=lambda: self.send_key(82)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(sys_frame, text="⚙ SETTINGS", width=75, height=38, fg_color="#455A64", command=lambda: self.send_key(176)).pack(side="left", expand=True, padx=3)

        # Volume & Power
        vol_frame = ctk.CTkFrame(right_col, fg_color="transparent")
        vol_frame.pack(fill="x", padx=30, pady=6)

        ctk.CTkButton(vol_frame, text="🔊 Vol +", width=65, height=34, command=lambda: self.send_key(24)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(vol_frame, text="🔉 Vol -", width=65, height=34, command=lambda: self.send_key(25)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(vol_frame, text="🔇 Mute", width=65, height=34, command=lambda: self.send_key(164)).pack(side="left", expand=True, padx=3)
        ctk.CTkButton(vol_frame, text="⏻ Power", width=65, height=34, fg_color="#C62828", hover_color="#E53935", command=lambda: self.send_key(26)).pack(side="left", expand=True, padx=3)

        # Mobile Gestures Frame
        gest_frame = ctk.CTkFrame(right_col, fg_color="transparent")
        gest_frame.pack(fill="x", padx=30, pady=(6, 8))
        ctk.CTkLabel(gest_frame, text="📱 Mobile Touch Gestures:", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90A4AE").pack(anchor="w", pady=(0, 4))
        g_btns = ctk.CTkFrame(gest_frame, fg_color="transparent")
        g_btns.pack(fill="x")
        ctk.CTkButton(g_btns, text="↑ Swipe Up", width=75, height=32, command=lambda: self.adb.shell("input swipe 500 1200 500 400 300")).pack(side="left", expand=True, padx=2)
        ctk.CTkButton(g_btns, text="↓ Swipe Down", width=75, height=32, command=lambda: self.adb.shell("input swipe 500 400 500 1200 300")).pack(side="left", expand=True, padx=2)
        ctk.CTkButton(g_btns, text="← Left", width=65, height=32, command=lambda: self.adb.shell("input swipe 800 600 200 600 300")).pack(side="left", expand=True, padx=2)
        ctk.CTkButton(g_btns, text="→ Right", width=65, height=32, command=lambda: self.adb.shell("input swipe 200 600 800 600 300")).pack(side="left", expand=True, padx=2)

    # --------------------------------------------------------------------------
    # Tab: Camera & CCTV Surveillance
    # --------------------------------------------------------------------------
    def setup_tab_cctv(self):
        container = ctk.CTkScrollableFrame(self.tab_cctv, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(
            container, text="📹 Camera & CCTV Surveillance Studio",
            font=ctk.CTkFont(size=17, weight="bold"), text_color="#00E676"
        ).pack(anchor="w", padx=10, pady=(6, 2))

        ctk.CTkLabel(
            container, text="Turn your Android device into a real-time CCTV monitor with microphone audio streaming, stealth mode, and recording.",
            font=ctk.CTkFont(size=13), text_color="#90A4AE"
        ).pack(anchor="w", padx=10, pady=(0, 12))

        cards_frame = ctk.CTkFrame(container, fg_color="transparent")
        cards_frame.pack(fill="both", expand=True, pady=4)

        # Card 1: CCTV Live Streams (Scrcpy Camera)
        cctv_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        cctv_card.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=4)

        ctk.CTkLabel(
            cctv_card, text="📡 Live CCTV Camera Streaming",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00E676"
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            cctv_card, text="Direct 1080p camera stream to PC with live microphone audio forwarding.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 12))

        btn_cctv_back = ctk.CTkButton(
            cctv_card, text="🚀 START BACK CAMERA CCTV (with Mic Audio)",
            font=ctk.CTkFont(size=13, weight="bold"), height=42,
            fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            command=lambda: self.launch_cctv(facing="back")
        )
        btn_cctv_back.pack(fill="x", padx=16, pady=6)

        btn_cctv_front = ctk.CTkButton(
            cctv_card, text="📷 START FRONT CAMERA CCTV (with Mic Audio)",
            font=ctk.CTkFont(size=13, weight="bold"), height=42,
            fg_color="#00B0FF", hover_color="#40C4FF", text_color="#000000",
            command=lambda: self.launch_cctv(facing="front")
        )
        btn_cctv_front.pack(fill="x", padx=16, pady=6)

        btn_cctv_stealth = ctk.CTkButton(
            cctv_card, text="🕵️ SENSOR STEALTH (Screen Dark + Background Stream)",
            font=ctk.CTkFont(size=13, weight="bold"), height=40,
            fg_color="#7C4DFF", hover_color="#B388FF", text_color="#ffffff",
            command=lambda: self.launch_cctv(facing="back", stealth=True, mode="sensor")
        )
        btn_cctv_stealth.pack(fill="x", padx=16, pady=5)

        btn_cctv_disp_stealth = ctk.CTkButton(
            cctv_card, text="🕶 TRUE DISPLAY STEALTH (Phone Screen 100% OFF)",
            font=ctk.CTkFont(size=13, weight="bold"), height=40,
            fg_color="#4A148C", hover_color="#6A1B9A", text_color="#ffffff",
            command=lambda: self.launch_cctv(stealth=True, mode="display_stealth")
        )
        btn_cctv_disp_stealth.pack(fill="x", padx=16, pady=5)

        btn_cctv_rec = ctk.CTkButton(
            cctv_card, text="🔴 RECORD LIVE CCTV TO MP4 FILE",
            font=ctk.CTkFont(size=13, weight="bold"), height=42,
            fg_color="#D50000", hover_color="#FF1744", text_color="#ffffff",
            command=lambda: self.launch_cctv(facing="back", record=True)
        )
        btn_cctv_rec.pack(fill="x", padx=16, pady=6)

        # Card 2: Native Camera & Screen Recorder
        cam_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        cam_card.pack(side="right", fill="both", expand=True, padx=(6, 0), pady=4)

        ctk.CTkLabel(
            cam_card, text="📸 Native Camera & Recording Controls",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00B0FF"
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            cam_card, text="Control device's native camera app and record live screen video.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 12))

        btn_open_cam = ctk.CTkButton(
            cam_card, text="📸 Open Native Camera App (Photo Mode)",
            height=38, fg_color="#263238", hover_color="#37474F",
            command=lambda: self.open_native_camera("photo")
        )
        btn_open_cam.pack(fill="x", padx=16, pady=6)

        btn_open_vid = ctk.CTkButton(
            cam_card, text="🎥 Open Native Camera App (Video Mode)",
            height=38, fg_color="#263238", hover_color="#37474F",
            command=lambda: self.open_native_camera("video")
        )
        btn_open_vid.pack(fill="x", padx=16, pady=6)

        btn_snap = ctk.CTkButton(
            cam_card, text="⚡ Trigger Shutter Snap (Take Photo)",
            font=ctk.CTkFont(weight="bold"), height=38,
            fg_color="#FFAB00", hover_color="#FFD740", text_color="#000000",
            command=self.snap_photo
        )
        btn_snap.pack(fill="x", padx=16, pady=6)

        btn_rec_15 = ctk.CTkButton(
            cam_card, text="🎬 Record Screen (15s Video -> Pull to PC)",
            font=ctk.CTkFont(weight="bold"), height=38,
            fg_color="#1E88E5", hover_color="#2196F3",
            command=lambda: self.record_live_screen(15)
        )
        btn_rec_15.pack(fill="x", padx=16, pady=6)

        btn_rec_30 = ctk.CTkButton(
            cam_card, text="🎬 Record Screen (30s Video -> Pull to PC)",
            font=ctk.CTkFont(weight="bold"), height=38,
            fg_color="#1E88E5", hover_color="#2196F3",
            command=lambda: self.record_live_screen(30)
        )
        btn_rec_30.pack(fill="x", padx=16, pady=6)

    # --------------------------------------------------------------------------
    # Tab: Wi-Fi Scanner & Universal Super Router Manager
    # --------------------------------------------------------------------------
    def setup_tab_network(self):
        main_scroll = ctk.CTkScrollableFrame(self.tab_network, fg_color="transparent")
        main_scroll.pack(fill="both", expand=True, padx=8, pady=8)

        # Top Banner: Router Telemetry & Health Bar
        self.top_telemetry_box = ctk.CTkFrame(main_scroll, fg_color="#141923", corner_radius=10)
        self.top_telemetry_box.pack(fill="x", padx=4, pady=(0, 10))

        t_row = ctk.CTkFrame(self.top_telemetry_box, fg_color="transparent")
        t_row.pack(fill="x", padx=14, pady=10)

        self.lbl_router_telemetry = ctk.CTkLabel(
            t_row,
            text="📡 Router Telemetry: Login below to read live CPU load, RAM, and Uptime.",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#00E5FF"
        )
        self.lbl_router_telemetry.pack(side="left")

        btn_t_wps = ctk.CTkButton(
            t_row, text="⚡ WPS Pair (2m)", width=120, height=30,
            fg_color="#7C4DFF", hover_color="#B388FF", text_color="#ffffff",
            font=ctk.CTkFont(weight="bold", size=11), command=self.on_wps_clicked
        )
        btn_t_wps.pack(side="right", padx=(6, 0))

        btn_t_refresh = ctk.CTkButton(
            t_row, text="🔄 Refresh All", width=100, height=30,
            fg_color="#263238", hover_color="#37474F", text_color="#ffffff",
            font=ctk.CTkFont(size=11), command=self.on_scan_network_clicked
        )
        btn_t_refresh.pack(side="right", padx=6)

        # Two-column container
        container = ctk.CTkFrame(main_scroll, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=0, pady=0)

        # Left Column: Connected Devices & Zero-ADB Remote Action Deck
        left_col = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10, width=540)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=0)

        top_left = ctk.CTkFrame(left_col, fg_color="transparent")
        top_left.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            top_left, text="👥 Network Devices & Zero-ADB Control",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00E676"
        ).pack(side="left")

        self.lbl_scan_count = ctk.CTkLabel(
            top_left, text="Ready to scan",
            font=ctk.CTkFont(size=11), text_color="#90A4AE"
        )
        self.lbl_scan_count.pack(side="right")

        ctk.CTkLabel(
            left_col, text="Live devices on Wi-Fi/LAN. Cut/Restore internet (firewall drop), Wake-on-LAN, Port Scan, Ping & TV Cast without ADB!",
            font=ctk.CTkFont(size=11), text_color="#90A4AE", wraplength=500
        ).pack(anchor="w", padx=14, pady=(0, 6))

        btn_scan_net = ctk.CTkButton(
            left_col, text="⚡ SCAN ALL CONNECTED DEVICES (NO PASS NEEDED)",
            font=ctk.CTkFont(size=12, weight="bold"), height=36,
            fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            command=self.on_scan_network_clicked
        )
        btn_scan_net.pack(fill="x", padx=14, pady=(0, 8))

        # Device List Scroll Frame
        self.net_devices_scroll = ctk.CTkScrollableFrame(left_col, fg_color="#141923", corner_radius=8, height=480)
        self.net_devices_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        # Right Column: Universal Super Router Wi-Fi & Firewall Manager
        right_col = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10, width=520)
        right_col.pack(side="right", fill="both", expand=True, padx=(6, 0), pady=0)

        ctk.CTkLabel(
            right_col, text="📡 Universal Super Router Manager",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00B0FF"
        ).pack(anchor="w", padx=14, pady=(12, 2))

        ctk.CTkLabel(
            right_col, text="UBUS/OpenWrt/Airtel/Nokia/GX/TP-Link/Jio. Change Wi-Fi, toggle radios, port forward & bind static IPs.",
            font=ctk.CTkFont(size=11), text_color="#90A4AE", wraplength=480
        ).pack(anchor="w", padx=14, pady=(0, 6))

        # Router Auth Row
        auth_box = ctk.CTkFrame(right_col, fg_color="#141923", corner_radius=8)
        auth_box.pack(fill="x", padx=14, pady=(0, 6))

        r_row1 = ctk.CTkFrame(auth_box, fg_color="transparent")
        r_row1.pack(fill="x", padx=8, pady=4)

        ctk.CTkLabel(r_row1, text="Router IP:", width=70, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
        self.entry_router_ip = ctk.CTkEntry(r_row1, width=110, height=28, font=ctk.CTkFont(size=11))
        self.entry_router_ip.insert(0, self.config.get("router_ip", "192.168.1.1"))
        self.entry_router_ip.pack(side="left", padx=2)

        ctk.CTkLabel(r_row1, text="User:", width=35, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", padx=(6, 0))
        self.entry_router_user = ctk.CTkEntry(r_row1, width=70, height=28, font=ctk.CTkFont(size=11))
        self.entry_router_user.insert(0, self.config.get("router_user", "admin"))
        self.entry_router_user.pack(side="left", padx=2)

        r_row2 = ctk.CTkFrame(auth_box, fg_color="transparent")
        r_row2.pack(fill="x", padx=8, pady=(0, 4))

        ctk.CTkLabel(r_row2, text="Password:", width=70, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
        self.entry_router_pass = ctk.CTkEntry(r_row2, width=130, height=28, font=ctk.CTkFont(size=11), show="*")
        self.entry_router_pass.insert(0, self.config.get("router_pass", "Darshil@123"))
        self.entry_router_pass.pack(side="left", padx=2)

        btn_show_pass = ctk.CTkButton(
            r_row2, text="👁", width=30, height=28, fg_color="#263238",
            command=self.toggle_router_pass_visibility
        )
        btn_show_pass.pack(side="left", padx=2)

        btn_r_login = ctk.CTkButton(
            r_row2, text="🔓 Login & Read", width=120, height=28,
            fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold", size=11), command=self.on_router_login_clicked
        )
        btn_r_login.pack(side="right", padx=2)

        # Wi-Fi Credentials Changer Box
        wifi_box = ctk.CTkFrame(right_col, fg_color="#141923", corner_radius=8)
        wifi_box.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkLabel(
            wifi_box, text="📶 Wi-Fi Credentials & Radio Master Switches",
            font=ctk.CTkFont(size=13, weight="bold"), text_color="#FFAB00"
        ).pack(anchor="w", padx=10, pady=(6, 2))

        self.lbl_current_wifi = ctk.CTkLabel(
            wifi_box, text="Current: Log in above to read active Wi-Fi",
            font=ctk.CTkFont(size=11), text_color="#90A4AE"
        )
        self.lbl_current_wifi.pack(anchor="w", padx=10, pady=(0, 4))

        w_row1 = ctk.CTkFrame(wifi_box, fg_color="transparent")
        w_row1.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(w_row1, text="Wi-Fi Name (SSID):", width=120, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
        self.entry_new_ssid = ctk.CTkEntry(w_row1, height=28, font=ctk.CTkFont(size=11))
        self.entry_new_ssid.pack(side="left", fill="x", expand=True, padx=2)

        w_row2 = ctk.CTkFrame(wifi_box, fg_color="transparent")
        w_row2.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(w_row2, text="Wi-Fi Password:", width=120, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
        self.entry_new_wifi_pass = ctk.CTkEntry(w_row2, height=28, font=ctk.CTkFont(size=11))
        self.entry_new_wifi_pass.pack(side="left", fill="x", expand=True, padx=2)

        # Radio Toggles Row
        w_radios = ctk.CTkFrame(wifi_box, fg_color="transparent")
        w_radios.pack(fill="x", padx=8, pady=4)

        self.btn_radio_24 = ctk.CTkButton(
            w_radios, text="2.4GHz Radio [ON]", height=28, fg_color="#1E88E5", hover_color="#2196F3",
            font=ctk.CTkFont(size=10, weight="bold"), command=lambda: self.on_toggle_radio("2.4g")
        )
        self.btn_radio_24.pack(side="left", fill="x", expand=True, padx=(0, 2))

        self.btn_radio_5 = ctk.CTkButton(
            w_radios, text="5GHz Radio [ON]", height=28, fg_color="#1E88E5", hover_color="#2196F3",
            font=ctk.CTkFont(size=10, weight="bold"), command=lambda: self.on_toggle_radio("5g")
        )
        self.btn_radio_5.pack(side="right", fill="x", expand=True, padx=(2, 0))

        btn_save_wifi = ctk.CTkButton(
            wifi_box, text="💾 SAVE & APPLY WI-FI CREDENTIALS",
            font=ctk.CTkFont(size=12, weight="bold"), height=32,
            fg_color="#FF6D00", hover_color="#FF9100", text_color="#000000",
            command=self.on_save_wifi_clicked
        )
        btn_save_wifi.pack(fill="x", padx=10, pady=(4, 6))

        # Advanced Router Features: Port Forwarding & DHCP Leases
        adv_box = ctk.CTkFrame(right_col, fg_color="#141923", corner_radius=8)
        adv_box.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkLabel(
            adv_box, text="⚙️ Advanced Router Hub (Port Forward & Static IP)",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#00E5FF"
        ).pack(anchor="w", padx=10, pady=(6, 4))

        adv_row = ctk.CTkFrame(adv_box, fg_color="transparent")
        adv_row.pack(fill="x", padx=8, pady=(0, 6))

        btn_vip_qos = ctk.CTkButton(
            adv_row, text="🚀 VIP Turbo QoS", height=30, fg_color="#FF8F00", hover_color="#FFA000", text_color="#000000",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.on_manage_vip_qos_clicked
        )
        btn_vip_qos.pack(side="left", fill="x", expand=True, padx=(0, 2))

        btn_port_fw = ctk.CTkButton(
            adv_row, text="🔀 Port Forward", height=30, fg_color="#37474F", hover_color="#455A64",
            font=ctk.CTkFont(size=11), command=self.on_manage_port_forwarding_clicked
        )
        btn_port_fw.pack(side="left", fill="x", expand=True, padx=2)

        btn_static_ip = ctk.CTkButton(
            adv_row, text="📌 Static IP", height=30, fg_color="#37474F", hover_color="#455A64",
            font=ctk.CTkFont(size=11), command=self.on_manage_static_leases_clicked
        )
        btn_static_ip.pack(side="right", fill="x", expand=True, padx=(2, 0))

        # Bottom Actions
        r_bottom = ctk.CTkFrame(right_col, fg_color="transparent")
        r_bottom.pack(fill="x", padx=14, pady=4)

        btn_reboot_r = ctk.CTkButton(
            r_bottom, text="🔄 Reboot Router", height=32, fg_color="#C62828", hover_color="#E53935",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.on_reboot_router_clicked
        )
        btn_reboot_r.pack(side="left", expand=True, fill="x", padx=(0, 3))

        btn_open_portal = ctk.CTkButton(
            r_bottom, text="🌐 Open Router Web Portal", height=32, fg_color="#1E88E5", hover_color="#2196F3",
            font=ctk.CTkFont(size=11), command=lambda: os.system(f"start http://{self.entry_router_ip.get().strip()}")
        )
        btn_open_portal.pack(side="right", expand=True, fill="x", padx=(3, 0))

    # --------------------------------------------------------------------------
    # Tab: Speaker & Audio Effects
    # --------------------------------------------------------------------------
    def setup_tab_speaker(self):
        container = ctk.CTkScrollableFrame(self.tab_speaker, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(
            container, text="🔊 Speaker & Audio Effects Deck",
            font=ctk.CTkFont(size=17, weight="bold"), text_color="#00E676"
        ).pack(anchor="w", padx=10, pady=(6, 2))

        ctk.CTkLabel(
            container, text="Play loud alarms, sirens, chimes, or custom audio files through the target device's speaker at MAX volume.",
            font=ctk.CTkFont(size=13), text_color="#90A4AE"
        ).pack(anchor="w", padx=10, pady=(0, 12))

        cards_frame = ctk.CTkFrame(container, fg_color="transparent")
        cards_frame.pack(fill="both", expand=True, pady=4)

        # Card 1: Volume Booster & Stop
        vol_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        vol_card.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=4)

        ctk.CTkLabel(
            vol_card, text="🎚 Master Speaker Volume",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00E676"
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            vol_card, text="Force device volume index to 15/15 (100% MAXIMUM) for media and alarms.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 14))

        btn_boost = ctk.CTkButton(
            vol_card, text="🚀 BOOST SPEAKER VOLUME TO 100% MAX",
            font=ctk.CTkFont(size=13, weight="bold"), height=46,
            fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            command=lambda: self.set_speaker_volume(15)
        )
        btn_boost.pack(fill="x", padx=16, pady=8)

        btn_stop = ctk.CTkButton(
            vol_card, text="⏹ STOP ALL AUDIO PLAYBACK",
            font=ctk.CTkFont(size=13, weight="bold"), height=46,
            fg_color="#D50000", hover_color="#FF1744", text_color="#ffffff",
            command=self.stop_audio_playback
        )
        btn_stop.pack(fill="x", padx=16, pady=8)

        # Card 2: Preset Sound Effects
        snd_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        snd_card.pack(side="right", fill="both", expand=True, padx=(6, 0), pady=4)

        ctk.CTkLabel(
            snd_card, text="🚨 Sound Triggers & Effects",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#FFAB00"
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            snd_card, text="Instantly push and blast preset audio effects through the device speaker.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 10))

        btn_siren = ctk.CTkButton(
            snd_card, text="🚨 Play Loud Police Siren",
            font=ctk.CTkFont(weight="bold"), height=36,
            fg_color="#D50000", hover_color="#FF1744",
            command=lambda: self.play_preset_sound("police_siren.wav")
        )
        btn_siren.pack(fill="x", padx=16, pady=5)

        btn_alarm = ctk.CTkButton(
            snd_card, text="⏰ Play Piercing Alarm Buzzer",
            font=ctk.CTkFont(weight="bold"), height=36,
            fg_color="#FF6D00", hover_color="#FF9100", text_color="#000000",
            command=lambda: self.play_preset_sound("loud_alarm.wav")
        )
        btn_alarm.pack(fill="x", padx=16, pady=5)

        btn_beep = ctk.CTkButton(
            snd_card, text="🔔 Play Beep Alert Chime",
            font=ctk.CTkFont(weight="bold"), height=36,
            fg_color="#29B6F6", hover_color="#4FC3F7", text_color="#000000",
            command=lambda: self.play_preset_sound("beep_alert.wav")
        )
        btn_beep.pack(fill="x", padx=16, pady=5)

        btn_ringtone = ctk.CTkButton(
            snd_card, text="🎵 Play Built-in System Ringtone",
            font=ctk.CTkFont(weight="bold"), height=36,
            fg_color="#7C4DFF", hover_color="#B388FF",
            command=self.play_system_ringtone
        )
        btn_ringtone.pack(fill="x", padx=16, pady=5)

        btn_custom = ctk.CTkButton(
            snd_card, text="📁 Play Custom Audio File from PC...",
            font=ctk.CTkFont(weight="bold"), height=36,
            fg_color="#263238", hover_color="#37474F",
            command=self.play_custom_audio_file
        )
        btn_custom.pack(fill="x", padx=16, pady=5)

    # --------------------------------------------------------------------------
    # Tab 2: Layout & Wallpapers
    # --------------------------------------------------------------------------
    def setup_tab_profiles(self):
        container = ctk.CTkScrollableFrame(self.tab_profiles, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # 1. Mode Switcher
        lbl = ctk.CTkLabel(container, text="🚀 TV Mode & Profile Switcher", font=ctk.CTkFont(size=17, weight="bold"), text_color="#00E676")
        lbl.pack(anchor="w", padx=10, pady=(10, 4))

        sub = ctk.CTkLabel(container, text="Toggle between ultra-fast debloated mode and factory stock mode with one click.", font=ctk.CTkFont(size=13), text_color="#90A4AE")
        sub.pack(anchor="w", padx=10, pady=(0, 12))

        cards_frame = ctk.CTkFrame(container, fg_color="transparent")
        cards_frame.pack(fill="x", pady=6)

        # Smooth Card
        smooth_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        smooth_card.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=4)

        ctk.CTkLabel(smooth_card, text="⚡ Smooth & DevLock Profile", font=ctk.CTkFont(size=15, weight="bold"), text_color="#00E676").pack(anchor="w", padx=16, pady=(14, 6))
        ctk.CTkLabel(
            smooth_card,
            text="• Disables 20 heavy background telemetry packages\n• Sets ultra-lightweight TvHome launcher\n• Locks Developer Options behind PIN 226462\n• Enables AdGuard Private DNS ad-blocking",
            justify="left", font=ctk.CTkFont(size=12), text_color="#CFD8DC"
        ).pack(anchor="w", padx=16, pady=4)

        btn_apply_smooth = ctk.CTkButton(
            smooth_card, text="Apply Smooth & Lock Mode", height=38, fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold"), command=self.apply_smooth_mode
        )
        btn_apply_smooth.pack(fill="x", padx=16, pady=(14, 16))

        # Stock Card
        stock_card = ctk.CTkFrame(cards_frame, fg_color="#1A222D", corner_radius=10)
        stock_card.pack(side="right", fill="both", expand=True, padx=(6, 0), pady=4)

        ctk.CTkLabel(stock_card, text="🔄 100% Factory Stock Profile", font=ctk.CTkFont(size=15, weight="bold"), text_color="#29B6F6").pack(anchor="w", padx=16, pady=(14, 6))
        ctk.CTkLabel(
            stock_card,
            text="• Re-enables all 20 preloaded bloatware packages\n• Restores Google Android TV Launcher\n• Removes DevLock and TvHome\n• Resets Network DNS back to default",
            justify="left", font=ctk.CTkFont(size=12), text_color="#CFD8DC"
        ).pack(anchor="w", padx=16, pady=4)

        btn_restore_stock = ctk.CTkButton(
            stock_card, text="Restore 100% Factory Stock", height=38, fg_color="#0288D1", hover_color="#03A9F4", text_color="#FFFFFF",
            font=ctk.CTkFont(weight="bold"), command=self.restore_stock_mode
        )
        btn_restore_stock.pack(fill="x", padx=16, pady=(14, 16))

        # 2. Wallpaper Changer Section
        lbl_wall = ctk.CTkLabel(container, text="🖼️ Wallpaper Changer", font=ctk.CTkFont(size=17, weight="bold"), text_color="#00E676")
        lbl_wall.pack(anchor="w", padx=10, pady=(20, 4))

        wall_card = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        wall_card.pack(fill="x", pady=6)

        ctk.CTkLabel(
            wall_card, text="Apply gorgeous 1080p high-res wallpapers directly to your TV launcher.",
            font=ctk.CTkFont(size=13), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(12, 8))

        presets_frame = ctk.CTkFrame(wall_card, fg_color="transparent")
        presets_frame.pack(fill="x", padx=16, pady=8)

        presets = [
            ("Aurora Dark (Teal/Violet)", "aurora.jpg"),
            ("Cyberpunk Horizon", "cyberpunk.jpg"),
            ("Deep Space", "deep_space.jpg"),
            ("Minimal Charcoal", "minimal_dark.jpg")
        ]

        for title, fname in presets:
            btn = ctk.CTkButton(
                presets_frame, text=title, height=36,
                command=lambda fn=fname: self.apply_preset_wallpaper(fn)
            )
            btn.pack(side="left", expand=True, padx=4)

        custom_row = ctk.CTkFrame(wall_card, fg_color="transparent")
        custom_row.pack(fill="x", padx=16, pady=(12, 16))

        btn_pick_wall = ctk.CTkButton(
            custom_row, text="📁 Choose Custom Image from PC (JPG/PNG)...", height=38,
            fg_color="#37474F", hover_color="#455A64", command=self.pick_and_apply_wallpaper
        )
        btn_pick_wall.pack(fill="x")

    # --------------------------------------------------------------------------
    # Tab 3: Dev Lock & Security
    # --------------------------------------------------------------------------
    def setup_tab_devlock(self):
        container = ctk.CTkFrame(self.tab_devlock, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=14, pady=14)

        card = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        card.pack(fill="both", expand=True, padx=4, pady=4)

        ctk.CTkLabel(
            card, text="🔒 Developer Mode Passcode Lock", font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00E676"
        ).pack(anchor="w", padx=24, pady=(20, 6))

        ctk.CTkLabel(
            card,
            text="Locks Developer options behind a 6-digit passcode. When anyone clicks 'Developer options' on the TV,\n"
                 "an on-screen TV remote keypad appears requiring passcode 226462 to proceed.",
            font=ctk.CTkFont(size=13), text_color="#B0BEC5", justify="left"
        ).pack(anchor="w", padx=24, pady=(0, 16))

        # Passcode display
        pass_row = ctk.CTkFrame(card, fg_color="#141923", corner_radius=8)
        pass_row.pack(fill="x", padx=24, pady=8)

        ctk.CTkLabel(pass_row, text="Active Passcode:", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=16, pady=12)
        
        self.entry_passcode = ctk.CTkEntry(pass_row, width=120, font=ctk.CTkFont(size=16, weight="bold"))
        self.entry_passcode.insert(0, self.config["passcode"])
        self.entry_passcode.pack(side="left", padx=10, pady=12)

        ctk.CTkLabel(
            pass_row, text="(Default: 226462)", font=ctk.CTkFont(size=13), text_color="#90A4AE"
        ).pack(side="left", padx=6)

        # Buttons
        actions_row = ctk.CTkFrame(card, fg_color="transparent")
        actions_row.pack(fill="x", padx=24, pady=20)

        btn_arm = ctk.CTkButton(
            actions_row, text="🔒 Install & Arm DevLock (226462)", height=44,
            fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold"), command=self.arm_devlock
        )
        btn_arm.pack(side="left", expand=True, padx=6)

        btn_disarm = ctk.CTkButton(
            actions_row, text="🔓 Disarm / Remove DevLock", height=44,
            fg_color="#C62828", hover_color="#D32F2F", text_color="#FFFFFF",
            font=ctk.CTkFont(weight="bold"), command=self.disarm_devlock
        )
        btn_disarm.pack(side="left", expand=True, padx=6)

        btn_enforce_adb = ctk.CTkButton(
            actions_row, text="🛡 Force ADB Always-On", height=44,
            fg_color="#1E88E5", hover_color="#2196F3", command=self.enforce_adb_always_on
        )
        btn_enforce_adb.pack(side="left", expand=True, padx=6)

        # TCP/IP & Wireless Debugging Lockdown Card
        tcp_card = ctk.CTkFrame(card, fg_color="#141923", corner_radius=8)
        tcp_card.pack(fill="x", padx=24, pady=(0, 14))
        ctk.CTkLabel(tcp_card, text="⚡ TCP/IP & Wireless Debugging Controls (Phones & TVs):", font=ctk.CTkFont(size=13, weight="bold"), text_color="#00E676").pack(anchor="w", padx=14, pady=(10, 6))
        
        tcp_row = ctk.CTkFrame(tcp_card, fg_color="transparent")
        tcp_row.pack(fill="x", padx=14, pady=(0, 10))
        
        ctk.CTkButton(tcp_row, text="1. Unlock Wireless TCP/IP (5555)", height=36, fg_color="#00C853", hover_color="#00E676", text_color="#000000", command=self.unlock_wireless_tcpip).pack(side="left", expand=True, padx=4)
        ctk.CTkButton(tcp_row, text="2. Lock Port 5555", height=36, fg_color="#1E88E5", hover_color="#2196F3", command=self.lock_port_5555).pack(side="left", expand=True, padx=4)
        ctk.CTkButton(tcp_row, text="3. Auto-Trust This PC", height=36, fg_color="#37474F", hover_color="#455A64", command=self.auto_trust_client).pack(side="left", expand=True, padx=4)

        # Information Box
        info_box = ctk.CTkTextbox(card, height=180, font=ctk.CTkFont(size=13))
        info_box.pack(fill="both", expand=True, padx=24, pady=(10, 20))
        info_box.insert("end", (
            "HOW THE PASSCODE PROTECTION WORKS:\n\n"
            "1. When someone opens Settings -> Device Preferences -> Developer options, DevLock intercepts the screen.\n"
            "2. It displays high-contrast buttons (0-9, Clear, Exit) navigable using the TV remote's D-pad.\n"
            "3. Entering 226462 unlocks Developer options for the current session.\n"
            "4. As soon as the user exits Settings (e.g. presses Home or switches apps), the lock re-arms automatically.\n"
            "5. If someone presses Exit or Back without entering the passcode, they are cleanly returned to the Home screen.\n"
            "6. ADB Watchdog actively prevents disabling USB debugging from Developer options."
        ))
        info_box.configure(state="disabled")

    # --------------------------------------------------------------------------
    # Tab 4: Sideload Hub (Download, Save to Downloads, Sideload to TV)
    # --------------------------------------------------------------------------
    def setup_tab_sideload(self):
        container = ctk.CTkScrollableFrame(self.tab_sideload, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # Header Banner
        head_frame = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        head_frame.pack(fill="x", padx=4, pady=(4, 10))

        title_row = ctk.CTkFrame(head_frame, fg_color="transparent")
        title_row.pack(fill="x", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            title_row, text="🚀 App Sideloading Center",
            font=ctk.CTkFont(size=17, weight="bold"), text_color="#00E676"
        ).pack(side="left")

        btn_open_dl = ctk.CTkButton(
            title_row, text="📂 Open PC Downloads Folder", height=32, fg_color="#37474F", hover_color="#455A64",
            command=self.open_downloads_folder
        )
        btn_open_dl.pack(side="right")

        ctk.CTkLabel(
            head_frame,
            text=f"Download APKs from anywhere on the web. Every downloaded app is automatically saved to your\n"
                 f"PC Downloads folder ({DOWNLOADS_DIR}) and installed directly onto your Android TV over ADB.",
            font=ctk.CTkFont(size=12), text_color="#B0BEC5", justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 14))

        # 1. Direct URL Sideload Card
        url_card = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        url_card.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            url_card, text="🌐 Sideload Any App via Direct Download URL",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#29B6F6"
        ).pack(anchor="w", padx=16, pady=(14, 6))

        url_input_row = ctk.CTkFrame(url_card, fg_color="transparent")
        url_input_row.pack(fill="x", padx=16, pady=4)

        self.entry_sideload_url = ctk.CTkEntry(
            url_input_row, height=36,
            placeholder_text="Paste direct APK download URL (e.g. https://github.com/.../app.apk)..."
        )
        self.entry_sideload_url.pack(side="left", fill="x", expand=True, padx=(0, 8))

        btn_start_url_sideload = ctk.CTkButton(
            url_input_row, text="⬇ Download & Sideload", height=36, fg_color="#00C853", hover_color="#00E676",
            text_color="#000000", font=ctk.CTkFont(weight="bold"),
            command=lambda: self.download_and_sideload(self.entry_sideload_url.get().strip())
        )
        btn_start_url_sideload.pack(side="right")

        # Options Row
        opt_row = ctk.CTkFrame(url_card, fg_color="transparent")
        opt_row.pack(fill="x", padx=16, pady=6)

        self.var_save_pc_dl = ctk.BooleanVar(value=True)
        self.var_push_tv_dl = ctk.BooleanVar(value=True)

        ctk.CTkCheckBox(opt_row, text="Save copy to PC Downloads folder", variable=self.var_save_pc_dl).pack(side="left", padx=(0, 20))
        ctk.CTkCheckBox(opt_row, text="Also push APK copy to TV /sdcard/Download/", variable=self.var_push_tv_dl).pack(side="left")

        # Progress bar & Status
        self.sideload_progress = ctk.CTkProgressBar(url_card, height=10)
        self.sideload_progress.pack(fill="x", padx=16, pady=(8, 4))
        self.sideload_progress.set(0)

        self.lbl_sideload_status = ctk.CTkLabel(
            url_card, text="Ready to sideload.", font=ctk.CTkFont(size=12), text_color="#90A4AE"
        )
        self.lbl_sideload_status.pack(anchor="w", padx=16, pady=(0, 14))

        # 2. Local PC File Sideload
        local_card = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        local_card.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            local_card, text="📁 Sideload Existing APK from Computer",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#00E676"
        ).pack(anchor="w", padx=16, pady=(12, 4))

        ctk.CTkLabel(
            local_card,
            text="Pick any APK file already on your PC. It will be copied to your Downloads folder and installed onto the TV.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 10))

        btn_local_sideload = ctk.CTkButton(
            local_card, text="📂 Choose APK File & Sideload to TV...", height=38,
            fg_color="#1E88E5", hover_color="#2196F3", font=ctk.CTkFont(weight="bold"),
            command=self.sideload_local_apk
        )
        btn_local_sideload.pack(fill="x", padx=16, pady=(0, 14))

        # 3. Curated Android TV Sideload Catalog
        cat_card = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=10)
        cat_card.pack(fill="x", padx=4, pady=6)

        ctk.CTkLabel(
            cat_card, text="🏪 Essential Android TV Apps (1-Click Sideload)",
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#FFD600"
        ).pack(anchor="w", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            cat_card,
            text="Curated popular apps for Android TV. Click any app to automatically download it to PC Downloads and install it onto your TV.",
            font=ctk.CTkFont(size=12), text_color="#90A4AE"
        ).pack(anchor="w", padx=16, pady=(0, 12))

        catalog_frame = ctk.CTkFrame(cat_card, fg_color="transparent")
        catalog_frame.pack(fill="x", padx=16, pady=(0, 14))

        for item in SIDELOAD_CATALOG:
            item_row = ctk.CTkFrame(catalog_frame, fg_color="#141923", corner_radius=8)
            item_row.pack(fill="x", pady=4)

            # Icon & Title
            left_info = ctk.CTkFrame(item_row, fg_color="transparent")
            left_info.pack(side="left", fill="both", expand=True, padx=12, pady=10)

            title_txt = f"{item['icon']}  {item['title']}"
            ctk.CTkLabel(
                left_info, text=title_txt, font=ctk.CTkFont(size=14, weight="bold"), text_color="#FFFFFF"
            ).pack(anchor="w")

            ctk.CTkLabel(
                left_info, text=item["desc"], font=ctk.CTkFont(size=12), text_color="#90A4AE"
            ).pack(anchor="w", pady=(2, 0))

            # Action button
            if item["url"].startswith("local:"):
                btn_dl = ctk.CTkButton(
                    item_row, text="⚡ Sideload", width=120, height=36,
                    fg_color="#7C4DFF", hover_color="#651FFF",
                    command=self.sideload_deadshot
                )
            else:
                btn_dl = ctk.CTkButton(
                    item_row, text="⬇ Sideload", width=120, height=36,
                    fg_color="#00C853", hover_color="#00E676", text_color="#000000",
                    font=ctk.CTkFont(weight="bold"),
                    command=lambda u=item["url"], fn=item["filename"]: self.download_and_sideload(u, fn)
                )
            btn_dl.pack(side="right", padx=12, pady=10)

    # --------------------------------------------------------------------------
    # Tab 5: File Manager (Send & View Files)
    # --------------------------------------------------------------------------
    def setup_tab_files(self):
        container = ctk.CTkFrame(self.tab_files, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # Top Bar: Remote path and actions
        top_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        top_bar.pack(fill="x", padx=4, pady=(0, 8))

        ctk.CTkLabel(top_bar, text="Remote Path:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=12, pady=10)

        self.current_remote_path = "/sdcard/"
        self.entry_remote_path = ctk.CTkEntry(top_bar, width=280)
        self.entry_remote_path.insert(0, self.current_remote_path)
        self.entry_remote_path.pack(side="left", padx=6, pady=10)
        self.entry_remote_path.bind("<Return>", lambda e: self.refresh_files(self.entry_remote_path.get()))

        btn_up = ctk.CTkButton(top_bar, text="⬆ Up", width=65, command=self.on_file_up_dir)
        btn_up.pack(side="left", padx=4)

        btn_refresh = ctk.CTkButton(top_bar, text="🔄 Refresh", width=75, command=lambda: self.refresh_files(self.entry_remote_path.get()))
        btn_refresh.pack(side="left", padx=4)

        # File List Scroll Frame
        self.file_scroll = ctk.CTkScrollableFrame(container, fg_color="#141923", corner_radius=8)
        self.file_scroll.pack(fill="both", expand=True, padx=4, pady=4)

        # Bottom Actions Bar
        bot_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        bot_bar.pack(fill="x", padx=4, pady=(8, 0))

        btn_push = ctk.CTkButton(
            bot_bar, text="📤 Send / Push File to TV", fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold"), command=self.on_push_file_clicked
        )
        btn_push.pack(side="left", padx=10, pady=10)

        btn_install_apk = ctk.CTkButton(
            bot_bar, text="📦 Install APK to TV", fg_color="#1E88E5", hover_color="#2196F3",
            command=self.on_install_custom_apk_clicked
        )
        btn_install_apk.pack(side="left", padx=6, pady=10)

        btn_pull = ctk.CTkButton(
            bot_bar, text="📥 Pull Selected File to PC", fg_color="#37474F", hover_color="#455A64",
            command=self.on_pull_file_clicked
        )
        btn_pull.pack(side="left", padx=6, pady=10)

        btn_pull_latest = ctk.CTkButton(
            bot_bar, text="📸 Pull Latest Photo (1-Click)", fg_color="#7B1FA2", hover_color="#9C27B0",
            font=ctk.CTkFont(weight="bold"), command=self.on_pull_latest_photo_clicked
        )
        btn_pull_latest.pack(side="left", padx=6, pady=10)

        btn_del = ctk.CTkButton(
            bot_bar, text="🗑 Delete Selected", fg_color="#C62828", hover_color="#D32F2F",
            command=self.on_delete_file_clicked
        )
        btn_del.pack(side="right", padx=10, pady=10)

        self.selected_file = None

    # --------------------------------------------------------------------------
    # Tab 6: Apps & Games ("View All")
    # --------------------------------------------------------------------------
    def setup_tab_apps(self):
        container = ctk.CTkFrame(self.tab_apps, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # Top Bar: Filter & Search
        top_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        top_bar.pack(fill="x", padx=4, pady=(0, 8))

        ctk.CTkLabel(top_bar, text="Filter:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=12, pady=10)

        self.app_filter_var = ctk.StringVar(value="All Apps")
        filter_opt = ctk.CTkOptionMenu(
            top_bar, values=["All Apps", "3rd-Party Apps (-3)", "System Apps (-s)", "Disabled Apps (-d)"],
            variable=self.app_filter_var, command=lambda v: self.refresh_apps()
        )
        filter_opt.pack(side="left", padx=6)

        ctk.CTkLabel(top_bar, text="Search:", font=ctk.CTkFont(size=13)).pack(side="left", padx=(15, 4))
        self.entry_app_search = ctk.CTkEntry(top_bar, width=160, placeholder_text="Filter by name...")
        self.entry_app_search.pack(side="left", padx=4)
        self.entry_app_search.bind("<KeyRelease>", lambda e: self.filter_app_list())

        btn_refresh_apps = ctk.CTkButton(top_bar, text="🔄 Refresh Apps", width=100, command=self.refresh_apps)
        btn_refresh_apps.pack(side="left", padx=10)

        # Special Gaming Banner (Deadshot.io)
        game_box = ctk.CTkFrame(container, fg_color="#241B2E", corner_radius=8, border_width=1, border_color="#7C4DFF")
        game_box.pack(fill="x", padx=4, pady=4)

        ctk.CTkLabel(
            game_box, text="🎯 Deadshot.io FPS (Keyboard & Mouse Game)",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#B388FF"
        ).pack(side="left", padx=16, pady=8)

        ctk.CTkLabel(
            game_box, text="Play full-screen FPS with WASD & Mouse Aiming directly on TV",
            font=ctk.CTkFont(size=12), text_color="#D1C4E9"
        ).pack(side="left", padx=10, pady=8)

        btn_install_deadshot = ctk.CTkButton(
            game_box, text="📦 Sideload Deadshot.io", width=170, fg_color="#7C4DFF", hover_color="#651FFF",
            command=self.sideload_deadshot
        )
        btn_install_deadshot.pack(side="right", padx=16, pady=8)

        # App List Scroll Frame
        self.app_scroll = ctk.CTkScrollableFrame(container, fg_color="#141923", corner_radius=8)
        self.app_scroll.pack(fill="both", expand=True, padx=4, pady=4)

        # App Action Buttons
        bot_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        bot_bar.pack(fill="x", padx=4, pady=(8, 0))

        btn_launch_app = ctk.CTkButton(bot_bar, text="🚀 Launch Selected App", fg_color="#00C853", hover_color="#00E676", text_color="#000000", command=self.on_launch_app_clicked)
        btn_launch_app.pack(side="left", padx=10, pady=10)

        btn_disable_app = ctk.CTkButton(bot_bar, text="⏸ Disable App", fg_color="#E65100", hover_color="#F57C00", command=self.on_disable_app_clicked)
        btn_disable_app.pack(side="left", padx=6, pady=10)

        btn_enable_app = ctk.CTkButton(bot_bar, text="▶ Enable App", fg_color="#1E88E5", hover_color="#2196F3", command=self.on_enable_app_clicked)
        btn_enable_app.pack(side="left", padx=6, pady=10)

        btn_uninstall_app = ctk.CTkButton(bot_bar, text="🗑 Uninstall App", fg_color="#C62828", hover_color="#D32F2F", command=self.on_uninstall_app_clicked)
        btn_uninstall_app.pack(side="right", padx=10, pady=10)

        self.installed_apps = []
        self.selected_app = None

    # --------------------------------------------------------------------------
    # Tab 7: ADB Command Prompt
    # --------------------------------------------------------------------------
    def setup_tab_cmd(self):
        container = ctk.CTkFrame(self.tab_cmd, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # Quick Presets
        presets_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        presets_bar.pack(fill="x", padx=4, pady=(0, 6))

        ctk.CTkLabel(presets_bar, text="Quick Presets:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=10, pady=8)

        presets = [
            ("Focused App", "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'"),
            ("Disabled Packages", "pm list packages -d"),
            ("Memory Info", "cat /proc/meminfo | head -n 8"),
            ("Top CPU", "top -n 1 -m 5"),
            ("Reboot TV", "reboot")
        ]

        for title, cmd_s in presets:
            btn = ctk.CTkButton(
                presets_bar, text=title, height=28, fg_color="#37474F", hover_color="#455A64",
                command=lambda cs=cmd_s: self.run_terminal_command(cs)
            )
            btn.pack(side="left", padx=4, pady=6)

        # Terminal Textbox
        self.term_box = ctk.CTkTextbox(
            container, fg_color="#0A0D14", text_color="#00E676",
            font=ctk.CTkFont(family="Consolas", size=13), corner_radius=8
        )
        self.term_box.pack(fill="both", expand=True, padx=4, pady=4)
        self.term_box.insert("end", "=== TV Commander ADB Terminal ===\nType shell commands below or click presets.\n\n")

        # Command Input Row
        input_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        input_bar.pack(fill="x", padx=4, pady=(6, 0))

        ctk.CTkLabel(input_bar, text="adb shell", font=ctk.CTkFont(family="Consolas", size=13, weight="bold"), text_color="#00E676").pack(side="left", padx=10, pady=8)

        self.cmd_history = []
        self.history_idx = -1

        self.entry_cmd = ctk.CTkEntry(input_bar, font=ctk.CTkFont(family="Consolas", size=13), placeholder_text="Enter shell command (e.g. pm list packages)...")
        self.entry_cmd.pack(side="left", fill="x", expand=True, padx=6, pady=8)
        self.entry_cmd.bind("<Return>", lambda e: self.on_execute_cmd_clicked())
        self.entry_cmd.bind("<Up>", self.on_cmd_history_up)
        self.entry_cmd.bind("<Down>", self.on_cmd_history_down)

        btn_run = ctk.CTkButton(input_bar, text="↵ Run", width=75, fg_color="#00C853", hover_color="#00E676", text_color="#000000", command=self.on_execute_cmd_clicked)
        btn_run.pack(side="left", padx=4)

        btn_clear = ctk.CTkButton(input_bar, text="🧹 Clear", width=65, fg_color="#37474F", hover_color="#455A64", command=self.clear_terminal)
        btn_clear.pack(side="left", padx=(4, 10))

    # --------------------------------------------------------------------------
    # Tab 8: Gemini AI Assistant
    # --------------------------------------------------------------------------
    def setup_tab_gemini(self):
        container = ctk.CTkFrame(self.tab_gemini, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=10)

        # API Key & Model Configuration Header
        api_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        api_bar.pack(fill="x", padx=4, pady=(0, 8))

        ctk.CTkLabel(api_bar, text="Gemini API Key:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=10, pady=8)

        self.entry_gemini_key = ctk.CTkEntry(api_bar, width=280, show="•", placeholder_text="Paste your Gemini API key here...")
        if self.config.get("gemini_api_key"):
            self.entry_gemini_key.insert(0, self.config["gemini_api_key"])
        self.entry_gemini_key.pack(side="left", padx=6, pady=8)

        btn_save_key = ctk.CTkButton(api_bar, text="Save Key", width=80, command=self.save_gemini_key)
        btn_save_key.pack(side="left", padx=4)

        ctk.CTkLabel(api_bar, text="Model:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(12, 4))
        self.gemini_model_var = ctk.StringVar(value=self.config.get("gemini_model", "gemini-2.5-flash"))
        model_opt = ctk.CTkOptionMenu(api_bar, values=["gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro"], variable=self.gemini_model_var)
        model_opt.pack(side="left", padx=4)

        # Quick AI Prompt Chips
        chips_bar = ctk.CTkFrame(container, fg_color="transparent")
        chips_bar.pack(fill="x", padx=4, pady=2)

        chips = [
            "⚡ Diagnose TV performance & lag",
            "🔍 Find high memory/battery hog packages",
            "📺 Recommend lightweight TV streaming apps",
            "🛡️ Check security & developer settings"
        ]
        for chip in chips:
            btn = ctk.CTkButton(
                chips_bar, text=chip, height=26, fg_color="#263238", hover_color="#37474F",
                font=ctk.CTkFont(size=11), command=lambda c=chip: self.ask_gemini(c)
            )
            btn.pack(side="left", padx=3, pady=2)

        # Chat Conversation History
        self.chat_box = ctk.CTkTextbox(
            container, fg_color="#10151E", text_color="#ECEFF1",
            font=ctk.CTkFont(size=13), corner_radius=8
        )
        self.chat_box.pack(fill="both", expand=True, padx=4, pady=6)
        self.chat_box.insert("end", "🤖 Gemini TV Assistant Ready.\nAsk any question about debloating, ADB automation, or fixing TV issues.\n\n")

        # Chat Input Bar
        chat_input_bar = ctk.CTkFrame(container, fg_color="#1A222D", corner_radius=8)
        chat_input_bar.pack(fill="x", padx=4, pady=(4, 0))

        self.entry_ai_prompt = ctk.CTkEntry(chat_input_bar, placeholder_text="Ask Gemini anything about your Android TV...")
        self.entry_ai_prompt.pack(side="left", fill="x", expand=True, padx=10, pady=8)
        self.entry_ai_prompt.bind("<Return>", lambda e: self.on_send_ai_clicked())

        btn_ask = ctk.CTkButton(
            chat_input_bar, text="Send ✨", width=90, fg_color="#7C4DFF", hover_color="#651FFF",
            font=ctk.CTkFont(weight="bold"), command=self.on_send_ai_clicked
        )
        btn_ask.pack(side="left", padx=4)

    # ==========================================================================
    # Logic: Connection & Background Monitoring
    # ==========================================================================
    def update_status_badge(self, connected, extra=""):
        if connected:
            self.status_badge.configure(
                text="🟢 CONNECTED", text_color="#00E676", fg_color="#142C1D"
            )
            if extra:
                self.lbl_device_model.configure(text=extra)
        else:
            self.status_badge.configure(
                text="🔴 OFFLINE", text_color="#FF5252", fg_color="#2A1B20"
            )
            self.lbl_device_model.configure(text="No device active")

    def on_connect_clicked(self):
        ip = self.entry_ip.get().strip()
        port = self.entry_port.get().strip()
        if not ip or not port:
            messagebox.showerror("Error", "Please provide a valid IP and Port.")
            return

        self.config["tv_ip"] = ip
        self.config["tv_port"] = int(port)
        save_config(self.config)
        self.adb = AdbBridge(ip, port)

        self.status_badge.configure(text="🟡 CONNECTING...", text_color="#FFD600", fg_color="#2E2812")

        def connect_task():
            success = self.adb.connect()
            is_conn = self.adb.is_connected()
            if is_conn:
                info = self.adb.get_device_info()
                self.after(0, lambda: self.update_status_badge(True, info))
                self.after(0, lambda: self.term_log(f"Successfully connected to {ip}:{port} [{info}]\n"))
                self.after(0, lambda: self.refresh_files())
                self.after(0, lambda: self.refresh_apps())
            else:
                self.after(0, lambda: self.update_status_badge(False))
                self.after(0, lambda: self.term_log(f"Failed to connect to {ip}:{port}\n"))

        threading.Thread(target=connect_task, daemon=True).start()

    def on_disconnect_clicked(self):
        def disc_task():
            self.adb.disconnect()
            self.after(0, lambda: self.update_status_badge(False))
            self.after(0, lambda: self.term_log("Disconnected.\n"))
        threading.Thread(target=disc_task, daemon=True).start()

    def on_scan_clicked(self):
        self.status_badge.configure(text="🔍 SCANNING...", text_color="#29B6F6", fg_color="#102534")

        def scan_worker():
            cur_ip = self.entry_ip.get().strip()
            prefix = ".".join(cur_ip.split(".")[:3])
            found_ip = None

            def test_ip(ip):
                s = socket.socket()
                s.settimeout(0.35)
                try:
                    s.connect((ip, 5555))
                    s.close()
                    return ip
                except:
                    return None

            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
                ips = [f"{prefix}.{i}" for i in range(1, 255)]
                for r in ex.map(test_ip, ips):
                    if r:
                        found_ip = r
                        break

            if found_ip:
                self.after(0, lambda: self.entry_ip.delete(0, "end"))
                self.after(0, lambda: self.entry_ip.insert(0, found_ip))
                self.after(0, lambda: self.term_log(f"Found active ADB target at {found_ip}:5555!\n"))
                self.after(0, self.on_connect_clicked)
            else:
                self.after(0, lambda: self.term_log(f"No active ADB target found on {prefix}.0/24 subnet.\n"))
                self.after(0, lambda: self.update_status_badge(self.adb.is_connected()))

        threading.Thread(target=scan_worker, daemon=True).start()

    def start_monitoring_thread(self):
        def poller():
            while True:
                time.sleep(5)
                conn = self.adb.is_connected()
                if conn:
                    info = self.adb.get_device_info()
                    self.after(0, lambda: self.update_status_badge(True, info))
                else:
                    self.after(0, lambda: self.update_status_badge(False))

        threading.Thread(target=poller, daemon=True).start()

    # ==========================================================================
    # Logic: Live View (Scrcpy) & Remote
    # ==========================================================================
    def launch_scrcpy(self):
        if not os.path.isfile(SCRCPY_PATH):
            messagebox.showerror("Error", f"scrcpy.exe not found at:\n{SCRCPY_PATH}")
            return

        cmd = [SCRCPY_PATH, "-s", self.adb.target, "--window-title=TV Live View"]
        if self.var_fullscreen.get():
            cmd.append("--fullscreen")
        if self.var_ontop.get():
            cmd.append("--always-on-top")
        if self.var_stayawake.get():
            cmd.append("--stay-awake")
        if self.var_nocontrol.get():
            cmd.append("--no-control")

        self.term_log(f"Launching scrcpy: {' '.join(cmd)}\n")

        def run_scrcpy():
            try:
                self.scrcpy_proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Scrcpy Error", str(e)))

        threading.Thread(target=run_scrcpy, daemon=True).start()

    def stop_scrcpy(self):
        if self.scrcpy_proc:
            try:
                self.scrcpy_proc.terminate()
            except Exception:
                pass
            self.scrcpy_proc = None

    def send_key(self, keycode):
        def key_worker():
            self.adb.keyevent(keycode)
        threading.Thread(target=key_worker, daemon=True).start()

    def send_text_to_tv(self):
        txt = self.entry_text_input.get().strip()
        if not txt:
            return
        self.entry_text_input.delete(0, "end")
        def text_worker():
            self.adb.text(txt)
            self.after(0, lambda: self.term_log(f"Sent text to TV: '{txt}'\n"))
        threading.Thread(target=text_worker, daemon=True).start()

    # ==========================================================================
    # Logic: Layout Profiles & Wallpapers
    # ==========================================================================
    def apply_smooth_mode(self):
        script = os.path.join(BASE_DIR, "Apply-Smooth-And-Lock.ps1")
        if not os.path.exists(script):
            messagebox.showerror("Error", "Apply-Smooth-And-Lock.ps1 not found.")
            return

        self.term_log("\n>>> APPLYING SMOOTH & DEVLOCK PROFILE...\n")
        def run_ps():
            cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                self.after(0, lambda l=line: self.term_log(l))
            proc.wait()
            self.after(0, lambda: messagebox.showinfo("Profile Applied", "TV is now in Smooth Mode with DevLock active (PIN: 226462)!"))
        threading.Thread(target=run_ps, daemon=True).start()

    def restore_stock_mode(self):
        script = os.path.join(BASE_DIR, "Restore-Stock-TV.ps1")
        if not os.path.exists(script):
            messagebox.showerror("Error", "Restore-Stock-TV.ps1 not found.")
            return

        self.term_log("\n>>> RESTORING FACTORY STOCK TV PROFILE...\n")
        def run_ps():
            cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                self.after(0, lambda l=line: self.term_log(l))
            proc.wait()
            self.after(0, lambda: messagebox.showinfo("Stock Restored", "TV is restored to 100% factory stock!"))
        threading.Thread(target=run_ps, daemon=True).start()

    def apply_preset_wallpaper(self, fname):
        fpath = os.path.join(WALLPAPERS_DIR, fname)
        if not os.path.isfile(fpath):
            messagebox.showerror("Error", f"Wallpaper not found: {fpath}")
            return
        self.push_wallpaper_to_tv(fpath)

    def pick_and_apply_wallpaper(self):
        fpath = filedialog.askopenfilename(
            title="Select Wallpaper Image",
            filetypes=[("Image Files", "*.jpg;*.jpeg;*.png;*.webp")]
        )
        if fpath:
            self.push_wallpaper_to_tv(fpath)

    def push_wallpaper_to_tv(self, local_path):
        self.term_log(f"Setting TV wallpaper from {os.path.basename(local_path)}...\n")

        def wall_task():
            remote_tvhome = "/sdcard/Android/data/com.gathin.tvhome/files/wallpaper.jpg"
            remote_pics = "/sdcard/Pictures/wallpaper.jpg"
            self.adb.shell("mkdir -p /sdcard/Android/data/com.gathin.tvhome/files")
            self.adb.shell("mkdir -p /sdcard/Pictures")
            self.adb.push(local_path, remote_tvhome)
            self.adb.push(local_path, remote_pics)
            self.adb.shell("am force-stop com.gathin.tvhome; am start -n com.gathin.tvhome/.MainActivity")
            self.after(0, lambda: self.term_log("Wallpaper applied and launcher refreshed!\n"))
            self.after(0, lambda: messagebox.showinfo("Success", "Wallpaper applied successfully!"))

        threading.Thread(target=wall_task, daemon=True).start()

    # ==========================================================================
    # Logic: Dev Lock & Security
    # ==========================================================================
    def arm_devlock(self):
        apk = os.path.join(APK_DIR, "DevLock.apk")
        if not os.path.isfile(apk):
            messagebox.showerror("Error", f"DevLock.apk not found at {apk}")
            return

        self.term_log("Arming Developer Lock (Passcode: 226462)...\n")

        def arm_task():
            self.adb.install_apk(apk)
            self.adb.shell("pm grant com.antigravity.devlock android.permission.WRITE_SECURE_SETTINGS")
            self.adb.shell("settings put secure enabled_accessibility_services com.antigravity.devlock/.DevLockAccessibilityService")
            self.adb.shell("settings put secure accessibility_enabled 1")
            self.after(0, lambda: self.term_log("DevLock is active! Developer options locked behind PIN 226462.\n"))
            self.after(0, lambda: messagebox.showinfo("Protected", "Developer Lock is armed! Passcode: 226462"))

        threading.Thread(target=arm_task, daemon=True).start()

    def disarm_devlock(self):
        self.term_log("Disarming Developer Lock...\n")

        def disarm_task():
            self.adb.shell("settings put secure enabled_accessibility_services ''")
            self.adb.shell("settings put secure accessibility_enabled 0")
            self.adb.shell("pm uninstall com.antigravity.devlock")
            self.after(0, lambda: self.term_log("DevLock uninstalled and removed.\n"))
            self.after(0, lambda: messagebox.showinfo("Disarmed", "Developer Lock removed."))

        threading.Thread(target=disarm_task, daemon=True).start()

    def enforce_adb_always_on(self):
        def enf_task():
            self.adb.shell("settings put global development_settings_enabled 1")
            self.adb.shell("settings put global adb_enabled 1")
            self.adb.shell("settings put global adb_wifi_enabled 1")
            self.after(0, lambda: self.term_log("ADB & Wireless Debugging forced ON.\n"))
            self.after(0, lambda: messagebox.showinfo("Enforced", "ADB and Wireless Debugging are enforced to stay ON."))

        threading.Thread(target=enf_task, daemon=True).start()

    def unlock_wireless_tcpip(self):
        def task():
            self.term_log("[+] Unlocking Wireless TCP/IP mode on port 5555...\n")
            proc = subprocess.run([ADB_PATH, "tcpip", "5555"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            out = proc.stdout.strip()
            self.term_log(f"[✓] {out or 'Port 5555 unlocked.'}\n")
            self.after(0, lambda: messagebox.showinfo("TCP/IP Unlocked", "Wireless TCP/IP mode enabled on port 5555!\nYou can now unplug the USB cable and continue wirelessly."))
        threading.Thread(target=task, daemon=True).start()

    def lock_port_5555(self):
        def task():
            self.term_log("[+] Locking ADB service port to 5555...\n")
            self.adb.shell("setprop service.adb.tcp.port 5555 && setprop persist.adb.tcp.port 5555 && settings put global adb_port 5555")
            self.term_log("[✓] Port 5555 locked in system properties and global settings.\n")
            self.after(0, lambda: messagebox.showinfo("Port Locked", "ADB service port locked to 5555."))
        threading.Thread(target=task, daemon=True).start()

    def auto_trust_client(self):
        def task():
            self.term_log("[+] Auto-trusting client device keys...\n")
            key_candidates = [
                os.path.join(os.path.expanduser("~"), ".android", "adbkey.pub"),
                os.path.join(os.environ.get("USERPROFILE", ""), ".android", "adbkey.pub")
            ]
            pubkey = None
            for k in key_candidates:
                if os.path.isfile(k):
                    pubkey = k
                    break
            if pubkey:
                with open(pubkey, "r", encoding="utf-8") as f:
                    kd = f.read().strip()
                self.adb.shell(f"echo '{kd}' >> /data/misc/adb/adb_keys 2>/dev/null || echo '{kd}' >> /sdcard/adb_keys")
            self.adb.shell("settings put global adb_allowed_connection_time 0")
            self.term_log("[✓] Host client ADB keys trusted automatically.\n")
            self.after(0, lambda: messagebox.showinfo("Auto-Trusted", "This PC has been permanently authorized on the target device."))
        threading.Thread(target=task, daemon=True).start()

    # ==========================================================================
    # Logic: Sideload Hub (Download, Save in Downloads, Sideload to TV)
    # ==========================================================================
    def open_downloads_folder(self):
        try:
            if not os.path.exists(DOWNLOADS_DIR):
                os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            os.startfile(DOWNLOADS_DIR)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open Downloads folder: {e}")

    def download_and_sideload(self, url, custom_filename=None):
        if not url:
            messagebox.showwarning("Warning", "Please provide a valid download URL.")
            return

        if custom_filename:
            filename = custom_filename
        else:
            filename = url.split("?")[0].split("/")[-1]
            if not filename.endswith(".apk"):
                filename += ".apk"

        dest_pc = os.path.join(DOWNLOADS_DIR, filename)
        self.sideload_progress.set(0)
        self.lbl_sideload_status.configure(text=f"Connecting to {url[:45]}...", text_color="#FFD600")
        self.term_log(f"\n[SIDELOAD] Starting download of {filename}...\nFrom: {url}\nSaving to: {dest_pc}\n")

        def dl_worker():
            try:
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                )
                with urllib.request.urlopen(req, timeout=40) as resp:
                    total_len = resp.headers.get("Content-Length")
                    total_bytes = int(total_len) if total_len and total_len.isdigit() else 0
                    downloaded = 0
                    chunk_size = 64 * 1024

                    with open(dest_pc, "wb") as f:
                        while True:
                            chunk = resp.read(chunk_size)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_bytes > 0:
                                pct = downloaded / total_bytes
                                self.after(0, lambda p=pct: self.sideload_progress.set(p))
                                mb_down = downloaded / (1024 * 1024)
                                mb_tot = total_bytes / (1024 * 1024)
                                msg = f"Downloading: {mb_down:.1f} MB / {mb_tot:.1f} MB ({int(pct*100)}%)"
                                self.after(0, lambda m=msg: self.lbl_sideload_status.configure(text=m, text_color="#29B6F6"))

                self.after(0, lambda: self.sideload_progress.set(1.0))
                self.after(0, lambda: self.lbl_sideload_status.configure(text="Download complete! Sideloading to TV...", text_color="#00E676"))
                self.after(0, lambda: self.term_log(f"[SIDELOAD] Saved in Downloads: {dest_pc}\n[SIDELOAD] Installing on TV via ADB...\n"))

                ok, out, err = self.adb.install_apk(dest_pc)
                if ok:
                    if self.var_push_tv_dl.get():
                        self.adb.shell("mkdir -p /sdcard/Download")
                        self.adb.push(dest_pc, f"/sdcard/Download/{filename}")
                        self.after(0, lambda: self.term_log(f"[SIDELOAD] Pushed copy to TV /sdcard/Download/{filename}\n"))

                    success_msg = f"Successfully installed {filename}!\nSaved in Downloads:\n{dest_pc}"
                    self.after(0, lambda: self.lbl_sideload_status.configure(text="Sideload Successful! Ready.", text_color="#00E676"))
                    self.after(0, lambda: self.term_log(f"[SIDELOAD] SUCCESS: {filename} installed on TV!\n"))
                    self.after(0, lambda: messagebox.showinfo("Sideload Success", success_msg))
                    self.after(0, self.refresh_apps)
                else:
                    err_msg = f"Download succeeded, but ADB install failed: {err} {out}"
                    self.after(0, lambda: self.lbl_sideload_status.configure(text="Install failed. See terminal.", text_color="#FF5252"))
                    self.after(0, lambda: self.term_log(f"[SIDELOAD] ERROR: {err_msg}\n"))
                    self.after(0, lambda: messagebox.showerror("Install Failed", err_msg))

            except Exception as e:
                self.after(0, lambda: self.lbl_sideload_status.configure(text=f"Error: {str(e)}", text_color="#FF5252"))
                self.after(0, lambda: self.term_log(f"[SIDELOAD] Exception: {str(e)}\n"))
                self.after(0, lambda: messagebox.showerror("Download Error", str(e)))

        threading.Thread(target=dl_worker, daemon=True).start()

    def sideload_deadshot(self):
        deadshot_apk = os.path.join(APK_DIR, "Deadshot.apk")
        if not os.path.isfile(deadshot_apk):
            messagebox.showerror("Error", f"Deadshot.apk not found at {deadshot_apk}")
            return

        dest_pc = os.path.join(DOWNLOADS_DIR, "Deadshot.apk")
        try:
            shutil.copy2(deadshot_apk, dest_pc)
        except Exception:
            pass

        self.term_log(f"[SIDELOAD] Saved Deadshot.apk to {dest_pc}\n[SIDELOAD] Sideloading quietly to TV...\n")
        def worker():
            ok, out, err = self.adb.install_apk(dest_pc)
            if ok:
                if self.var_push_tv_dl.get():
                    self.adb.shell("mkdir -p /sdcard/Download")
                    self.adb.push(dest_pc, "/sdcard/Download/Deadshot.apk")
                self.after(0, lambda: self.term_log("[SIDELOAD] Deadshot.io sideloaded successfully! (Silent install)\n"))
                self.after(0, lambda: messagebox.showinfo("Sideloaded", f"Deadshot.io installed and saved to Downloads:\n{dest_pc}"))
                self.after(0, self.refresh_apps)
            else:
                self.after(0, lambda: self.term_log(f"[SIDELOAD] Failed: {err} {out}\n"))
        threading.Thread(target=worker, daemon=True).start()

    def sideload_local_apk(self):
        local_apk = filedialog.askopenfilename(
            title="Select APK to Sideload",
            filetypes=[("Android Packages", "*.apk")]
        )
        if not local_apk:
            return

        filename = os.path.basename(local_apk)
        dest_pc = os.path.join(DOWNLOADS_DIR, filename)
        if os.path.abspath(local_apk) != os.path.abspath(dest_pc):
            try:
                shutil.copy2(local_apk, dest_pc)
                self.term_log(f"[SIDELOAD] Copied {filename} to {DOWNLOADS_DIR}\n")
            except Exception as e:
                print(f"Copy error: {e}")

        self.term_log(f"[SIDELOAD] Installing {filename} to TV...\n")
        def worker():
            ok, out, err = self.adb.install_apk(dest_pc)
            if ok:
                if self.var_push_tv_dl.get():
                    self.adb.shell("mkdir -p /sdcard/Download")
                    self.adb.push(dest_pc, f"/sdcard/Download/{filename}")
                self.after(0, lambda: self.term_log(f"[SIDELOAD] Successfully installed {filename}!\n"))
                self.after(0, lambda: messagebox.showinfo("Sideloaded", f"Installed {filename}!\nSaved in Downloads:\n{dest_pc}"))
                self.after(0, self.refresh_apps)
            else:
                self.after(0, lambda: self.term_log(f"[SIDELOAD] Error installing: {err} {out}\n"))
                self.after(0, lambda: messagebox.showerror("Install Failed", f"{err}\n{out}"))
        threading.Thread(target=worker, daemon=True).start()

    # ==========================================================================
    # Logic: File Manager
    # ==========================================================================
    def refresh_files(self, path=None):
        if path:
            self.current_remote_path = path
        else:
            path = self.current_remote_path

        self.entry_remote_path.delete(0, "end")
        self.entry_remote_path.insert(0, path)

        for widget in self.file_scroll.winfo_children():
            widget.destroy()

        loading_lbl = ctk.CTkLabel(self.file_scroll, text="Loading directory contents...", text_color="#90A4AE")
        loading_lbl.pack(pady=20)

        def file_task():
            items = self.adb.list_dir(path)
            self.after(0, lambda: self.populate_file_list(items))

        threading.Thread(target=file_task, daemon=True).start()

    def populate_file_list(self, items):
        for widget in self.file_scroll.winfo_children():
            widget.destroy()

        if not items:
            ctk.CTkLabel(self.file_scroll, text="Empty Directory", text_color="#90A4AE").pack(pady=20)
            return

        self.selected_file = None
        items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))

        for item in items:
            row = ctk.CTkFrame(self.file_scroll, fg_color="#18202A", corner_radius=6, height=36)
            row.pack(fill="x", padx=4, pady=2)

            icon = "📁" if item["is_dir"] else "📄"
            lbl_name = ctk.CTkLabel(row, text=f"{icon}  {item['name']}", font=ctk.CTkFont(size=13), anchor="w")
            lbl_name.pack(side="left", padx=12, fill="x", expand=True)

            lbl_size = ctk.CTkLabel(row, text=item["size"], font=ctk.CTkFont(size=12), text_color="#90A4AE")
            lbl_size.pack(side="right", padx=14)

            if item["is_dir"]:
                row.bind("<Double-Button-1>", lambda e, n=item["name"]: self.on_dir_double_click(n))
                lbl_name.bind("<Double-Button-1>", lambda e, n=item["name"]: self.on_dir_double_click(n))
            else:
                row.bind("<Button-1>", lambda e, r=row, it=item: self.select_file_item(r, it))
                lbl_name.bind("<Button-1>", lambda e, r=row, it=item: self.select_file_item(r, it))

    def select_file_item(self, row_widget, item):
        self.selected_file = item["name"]
        for c in self.file_scroll.winfo_children():
            c.configure(fg_color="#18202A")
        row_widget.configure(fg_color="#263E5A")

    def on_dir_double_click(self, dir_name):
        new_path = os.path.join(self.current_remote_path, dir_name).replace("\\", "/")
        if not new_path.endswith("/"):
            new_path += "/"
        self.refresh_files(new_path)

    def on_file_up_dir(self):
        parts = [p for p in self.current_remote_path.split("/") if p]
        if len(parts) > 1:
            parent = "/" + "/".join(parts[:-1]) + "/"
        else:
            parent = "/sdcard/"
        self.refresh_files(parent)

    def on_push_file_clicked(self):
        local_file = filedialog.askopenfilename(title="Select File to Send to TV")
        if not local_file:
            return
        dest = os.path.join(self.current_remote_path, os.path.basename(local_file)).replace("\\", "/")
        self.term_log(f"Sending {os.path.basename(local_file)} to TV: {dest}...\n")

        def push_worker():
            ok, out, err = self.adb.push(local_file, dest)
            if ok:
                self.after(0, lambda: self.term_log(f"File sent successfully: {dest}\n"))
                self.after(0, lambda: self.refresh_files())
                self.after(0, lambda: messagebox.showinfo("Success", f"File sent to {dest}"))
            else:
                self.after(0, lambda: self.term_log(f"Failed to send file: {err}\n"))

        threading.Thread(target=push_worker, daemon=True).start()

    def on_pull_file_clicked(self):
        if not self.selected_file:
            messagebox.showwarning("Warning", "Please click to select a file from the list first.")
            return
        dest_dir = filedialog.askdirectory(title="Select PC Folder to Save Downloaded File")
        if not dest_dir:
            return
        remote_file = os.path.join(self.current_remote_path, self.selected_file).replace("\\", "/")
        local_dest = os.path.join(dest_dir, self.selected_file)

        self.term_log(f"Downloading {remote_file} -> {local_dest}...\n")

        def pull_worker():
            ok, out, err = self.adb.pull(remote_file, local_dest)
            if ok:
                self.after(0, lambda: self.term_log(f"Downloaded to {local_dest}\n"))
                self.after(0, lambda: messagebox.showinfo("Downloaded", f"File saved to:\n{local_dest}"))
            else:
                self.after(0, lambda: self.term_log(f"Pull failed: {err}\n"))

        threading.Thread(target=pull_worker, daemon=True).start()

    def on_delete_file_clicked(self):
        if not self.selected_file:
            messagebox.showwarning("Warning", "Please click to select a file first.")
            return
        remote_file = os.path.join(self.current_remote_path, self.selected_file).replace("\\", "/")
        if not messagebox.askyesno("Confirm Delete", f"Delete {remote_file} on TV?"):
            return

        def del_worker():
            self.adb.shell(f"rm -rf '{remote_file}'")
            self.after(0, lambda: self.refresh_files())

        threading.Thread(target=del_worker, daemon=True).start()

    def on_install_custom_apk_clicked(self):
        apk_path = filedialog.askopenfilename(title="Select APK to Install on TV", filetypes=[("Android Packages", "*.apk")])
        if not apk_path:
            return

        self.term_log(f"Installing APK: {os.path.basename(apk_path)}...\n")

        def apk_worker():
            ok, out, err = self.adb.install_apk(apk_path)
            if ok:
                self.after(0, lambda: self.term_log(f"APK installed successfully: {os.path.basename(apk_path)}\n"))
                self.after(0, lambda: messagebox.showinfo("Installed", f"APK {os.path.basename(apk_path)} installed!"))
                self.after(0, self.refresh_apps)
            else:
                self.after(0, lambda: self.term_log(f"Install error: {err} {out}\n"))

        threading.Thread(target=apk_worker, daemon=True).start()

    # ==========================================================================
    # Logic: Apps & Games
    # ==========================================================================
    def refresh_apps(self):
        for widget in self.app_scroll.winfo_children():
            widget.destroy()

        ctk.CTkLabel(self.app_scroll, text="Fetching package list...", text_color="#90A4AE").pack(pady=20)

        flag_map = {
            "All Apps": "",
            "3rd-Party Apps (-3)": "-3",
            "System Apps (-s)": "-s",
            "Disabled Apps (-d)": "-d"
        }
        flg = flag_map.get(self.app_filter_var.get(), "")

        def app_task():
            ok, out, _ = self.adb.shell(f"pm list packages {flg}")
            pkgs = []
            if ok and out:
                for line in out.splitlines():
                    if line.startswith("package:"):
                        pkgs.append(line.replace("package:", "").strip())
            pkgs.sort()
            self.installed_apps = pkgs
            self.after(0, self.render_app_list)

        threading.Thread(target=app_task, daemon=True).start()

    def render_app_list(self):
        for widget in self.app_scroll.winfo_children():
            widget.destroy()

        search_query = self.entry_app_search.get().strip().lower()
        filtered = [p for p in self.installed_apps if search_query in p.lower()]

        if not filtered:
            ctk.CTkLabel(self.app_scroll, text="No matching apps found.", text_color="#90A4AE").pack(pady=20)
            return

        self.selected_app = None

        for pkg in filtered:
            row = ctk.CTkFrame(self.app_scroll, fg_color="#18202A", corner_radius=6, height=36)
            row.pack(fill="x", padx=4, pady=2)

            lbl = ctk.CTkLabel(row, text=pkg, font=ctk.CTkFont(size=13), anchor="w")
            lbl.pack(side="left", padx=12, fill="x", expand=True)

            row.bind("<Button-1>", lambda e, r=row, p=pkg: self.select_app_item(r, p))
            lbl.bind("<Button-1>", lambda e, r=row, p=pkg: self.select_app_item(r, p))

    def select_app_item(self, row_widget, pkg):
        self.selected_app = pkg
        for c in self.app_scroll.winfo_children():
            c.configure(fg_color="#18202A")
        row_widget.configure(fg_color="#263E5A")

    def filter_app_list(self):
        self.render_app_list()

    def on_launch_app_clicked(self):
        if not self.selected_app:
            messagebox.showwarning("Warning", "Select an app from the list first.")
            return
        pkg = self.selected_app
        self.term_log(f"Launching app: {pkg}...\n")
        def launch_worker():
            self.adb.shell(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
        threading.Thread(target=launch_worker, daemon=True).start()

    def on_disable_app_clicked(self):
        if not self.selected_app:
            return
        pkg = self.selected_app
        self.term_log(f"Disabling package: {pkg}...\n")
        def dis_worker():
            self.adb.shell(f"pm disable-user --user 0 {pkg}")
            self.after(0, self.refresh_apps)
        threading.Thread(target=dis_worker, daemon=True).start()

    def on_enable_app_clicked(self):
        if not self.selected_app:
            return
        pkg = self.selected_app
        self.term_log(f"Enabling package: {pkg}...\n")
        def en_worker():
            self.adb.shell(f"pm enable --user 0 {pkg}")
            self.after(0, self.refresh_apps)
        threading.Thread(target=en_worker, daemon=True).start()

    def on_uninstall_app_clicked(self):
        if not self.selected_app:
            return
        pkg = self.selected_app
        if not messagebox.askyesno("Confirm Uninstall", f"Uninstall {pkg} from TV?"):
            return
        self.term_log(f"Uninstalling {pkg}...\n")
        def un_worker():
            self.adb.shell(f"pm uninstall {pkg}")
            self.after(0, self.refresh_apps)
        threading.Thread(target=un_worker, daemon=True).start()

    # ==========================================================================
    # Logic: ADB Command Prompt
    # ==========================================================================
    def term_log(self, text):
        self.term_box.insert("end", text)
        self.term_box.see("end")

    def clear_terminal(self):
        self.term_box.delete("1.0", "end")

    def run_terminal_command(self, cmd_str):
        self.term_log(f"$ {cmd_str}\n")
        def cmd_task():
            ok, out, err = self.adb.shell(cmd_str)
            if out:
                self.after(0, lambda o=out: self.term_log(o + "\n"))
            if err:
                self.after(0, lambda e=err: self.term_log("[STDERR] " + e + "\n"))
        threading.Thread(target=cmd_task, daemon=True).start()

    def on_execute_cmd_clicked(self):
        cmd = self.entry_cmd.get().strip()
        if not cmd:
            return
        self.cmd_history.append(cmd)
        self.history_idx = len(self.cmd_history)
        self.entry_cmd.delete(0, "end")
        self.run_terminal_command(cmd)

    def on_cmd_history_up(self, event):
        if self.cmd_history and self.history_idx > 0:
            self.history_idx -= 1
            self.entry_cmd.delete(0, "end")
            self.entry_cmd.insert(0, self.cmd_history[self.history_idx])

    def on_cmd_history_down(self, event):
        if self.cmd_history and self.history_idx < len(self.cmd_history) - 1:
            self.history_idx += 1
            self.entry_cmd.delete(0, "end")
            self.entry_cmd.insert(0, self.cmd_history[self.history_idx])
        else:
            self.history_idx = len(self.cmd_history)
            self.entry_cmd.delete(0, "end")

    # ==========================================================================
    # Logic: Gemini AI Assistant
    # ==========================================================================
    def save_gemini_key(self):
        key = self.entry_gemini_key.get().strip()
        self.config["gemini_api_key"] = key
        self.config["gemini_model"] = self.gemini_model_var.get()
        save_config(self.config)
        self.gemini = GeminiClient(key, self.gemini_model_var.get())
        messagebox.showinfo("Saved", "Gemini API configuration saved successfully!")

    def ask_gemini(self, prompt_text):
        self.entry_ai_prompt.delete(0, "end")
        self.entry_ai_prompt.insert(0, prompt_text)
        self.on_send_ai_clicked()

    def on_send_ai_clicked(self):
        prompt = self.entry_ai_prompt.get().strip()
        if not prompt:
            return

        self.entry_ai_prompt.delete(0, "end")
        self.chat_box.insert("end", f"\n👤 You:\n{prompt}\n\n")
        self.chat_box.insert("end", "🤖 Gemini thinking...\n")
        self.chat_box.see("end")

        def ai_worker():
            conn = self.adb.is_connected()
            context = f"Device IP: {self.adb.target}, Connected: {conn}"
            reply = self.gemini.query(prompt, context=context)

            def update_chat():
                content = self.chat_box.get("1.0", "end")
                if "🤖 Gemini thinking...\n" in content:
                    idx = content.rfind("🤖 Gemini thinking...\n")
                    self.chat_box.delete(f"1.0 + {idx} chars", "end")
                self.chat_box.insert("end", f"✨ Gemini:\n{reply}\n\n")
                self.chat_box.see("end")

            self.after(0, update_chat)

        threading.Thread(target=ai_worker, daemon=True).start()


    # ==========================================================================
    # Logic: Camera, CCTV & Surveillance Studio
    # ==========================================================================
    def launch_cctv(self, facing="back", stealth=False, record=False, mode="sensor"):
        if not os.path.isfile(SCRCPY_PATH):
            messagebox.showerror("Error", f"scrcpy.exe not found at:\n{SCRCPY_PATH}")
            return

        title = f"CCTV LIVE - {self.adb.target} ({facing.upper()} CAM)"
        if stealth:
            title += " [STEALTH CCTV]"

        if mode == "display_stealth":
            # True Display Stealth: Open camera app, stream display with physical screen 100% OFF!
            self.term_log("Launching Display Stealth CCTV (Native Camera + Screen OFF)...\n")
            self.adb.shell("am start -a android.media.action.STILL_IMAGE_CAMERA")
            cmd = [
                SCRCPY_PATH, "-s", self.adb.target,
                f"--window-title={title}",
                "--turn-screen-off",
                "--stay-awake"
            ]
        else:
            # Direct Camera Sensor mode (scrcpy background sensor stream)
            cmd = [
                SCRCPY_PATH, "-s", self.adb.target,
                f"--window-title={title}",
                "--video-source=camera",
                f"--camera-facing={facing}",
                "--camera-size=1920x1080",
                "--camera-fps=30",
                "--audio-source=mic",
                "--stay-awake"
            ]
            if stealth:
                # Dim screen to 0 so it's dark without crashing Scrcpy camera server
                self.term_log("Dimming device screen to dark for stealth surveillance...\n")
                self.adb.shell("settings put system screen_brightness_mode 0; settings put system screen_brightness 0")

        if record:
            out_file = os.path.join(DOWNLOADS_DIR, f"cctv_{int(time.time())}.mp4")
            cmd.append(f"--record={out_file}")
            self.term_log(f"Recording CCTV stream directly to: {out_file}\n")

        self.term_log(f"Launching CCTV stream: {' '.join(cmd)}\n")

        def run_cctv():
            try:
                p = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                p.wait()
                if stealth and mode != "display_stealth":
                    self.adb.shell("settings put system screen_brightness 128")
            except Exception as e:
                self.after(0, lambda: self.term_log(f"Error launching CCTV: {e}\n"))

        threading.Thread(target=run_cctv, daemon=True).start()

    def open_native_camera(self, mode="photo"):
        action = "android.media.action.STILL_IMAGE_CAMERA" if mode == "photo" else "android.media.action.VIDEO_CAMERA"
        self.term_log(f"Opening camera ({mode} mode)...\n")
        threading.Thread(target=lambda: self.adb.shell(f"am start -a {action}"), daemon=True).start()

    def snap_photo(self):
        self.term_log("Triggering photo shutter...\n")
        threading.Thread(target=lambda: self.adb.shell("input keyevent 27 || input keyevent 24"), daemon=True).start()

    def record_live_screen(self, duration=15):
        out_file = os.path.join(DOWNLOADS_DIR, f"screen_rec_{int(time.time())}.mp4")
        self.term_log(f"Recording {duration}s live video on {self.adb.target}...\n")

        def rec_worker():
            remote_tmp = "/sdcard/deck_rec.mp4"
            self.adb.shell(f"screenrecord --time-limit {duration} --bit-rate 6000000 {remote_tmp}", timeout=duration + 10)
            self.after(0, lambda: self.term_log(f"Pulling recorded video to PC: {out_file}...\n"))
            ok, out, err = self.adb.pull(remote_tmp, out_file)
            self.adb.shell(f"rm -f {remote_tmp}")
            if ok and os.path.isfile(out_file):
                self.after(0, lambda: self.term_log(f"Recorded video saved to {out_file}\n"))
                self.after(0, lambda: messagebox.showinfo("Video Saved", f"Recorded video saved to:\n{out_file}"))
            else:
                self.after(0, lambda: self.term_log(f"Failed to pull video: {err}\n"))

        threading.Thread(target=rec_worker, daemon=True).start()

    # ==========================================================================
    # Logic: Speaker & Audio Effects Deck
    # ==========================================================================
    def set_speaker_volume(self, level=15):
        self.term_log(f"Boosting speaker volume to {level}/15 MAX...\n")
        def vol_worker():
            self.adb.shell(f"cmd media_session volume --stream 3 --set {level}")
            self.adb.shell(f"cmd media_session volume --stream 4 --set {level}")
            self.after(0, lambda: self.term_log(f"Speaker volume boosted to index {level} (100% MAX).\n"))
            self.after(0, lambda: messagebox.showinfo("Volume Boosted", f"Speaker volume set to {level}/15 MAX!"))
        threading.Thread(target=vol_worker, daemon=True).start()

    def stop_audio_playback(self):
        self.term_log("Stopping all audio playback...\n")
        def stop_worker():
            self.adb.shell("input keyevent 86")
            self.adb.shell("input keyevent 127")
            self.adb.shell("input keyevent 3")
            self.after(0, lambda: self.term_log("Audio playback stopped.\n"))
        threading.Thread(target=stop_worker, daemon=True).start()

    def play_preset_sound(self, sound_filename):
        local_path = os.path.join(SOUNDS_DIR, sound_filename)
        if not os.path.isfile(local_path):
            messagebox.showerror("Error", f"Sound file not found: {local_path}")
            return
        self.term_log(f"Playing preset sound: {sound_filename}...\n")

        def snd_worker():
            self.adb.shell("cmd media_session volume --stream 3 --set 15")
            self.adb.shell("cmd media_session volume --stream 4 --set 15")
            remote_tmp = f"/data/local/tmp/{sound_filename}"
            self.adb.push(local_path, remote_tmp)
            self.adb.shell(f"am start -a android.intent.action.VIEW -d file://{remote_tmp} -t audio/wav")
            self.after(0, lambda: self.term_log(f"Playing {sound_filename} over speaker.\n"))

        threading.Thread(target=snd_worker, daemon=True).start()

    def play_system_ringtone(self):
        self.term_log("Playing built-in system ringtone...\n")
        def ring_worker():
            self.adb.shell("cmd media_session volume --stream 3 --set 15")
            self.adb.shell("cmd media_session volume --stream 4 --set 15")
            self.adb.shell("am start -a android.intent.action.VIEW -d file:///system/media/audio/ringtones/POCO.ogg -t audio/* || am start -a android.intent.action.VIEW -d file:///system/media/audio/alarms/AlarmClock.ogg -t audio/*")
            self.after(0, lambda: self.term_log("System ringtone triggered over speaker.\n"))
        threading.Thread(target=ring_worker, daemon=True).start()

    def play_custom_audio_file(self):
        local_file = filedialog.askopenfilename(
            title="Select Audio File to Play on Target Speaker",
            filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.m4a *.aac"), ("All Files", "*.*")]
        )
        if not local_file:
            return

        fname = os.path.basename(local_file)
        self.term_log(f"Pushing and playing custom audio: {fname}...\n")

        def custom_worker():
            self.adb.shell("cmd media_session volume --stream 3 --set 15")
            self.adb.shell("cmd media_session volume --stream 4 --set 15")
            remote_tmp = f"/data/local/tmp/{fname}"
            self.adb.push(local_file, remote_tmp)
            self.adb.shell(f"am start -a android.intent.action.VIEW -d file://{remote_tmp} -t audio/*")
            self.after(0, lambda: self.term_log(f"Playing {fname} over target speaker.\n"))

        threading.Thread(target=custom_worker, daemon=True).start()

    # ==========================================================================
    # Logic: 1-Click Pull Latest Photo
    # ==========================================================================
    def on_pull_latest_photo_clicked(self):
        self.term_log("Searching for latest photo on target device...\n")

        def photo_worker():
            find_cmd = "ls -t /sdcard/DCIM/Camera/* /sdcard/Pictures/* /sdcard/Download/* 2>/dev/null | head -n 1"
            ok, latest, err = self.adb.shell(find_cmd)
            latest = latest.strip()
            if not latest or "No such file" in latest or "*" in latest:
                self.after(0, lambda: self.term_log("No recent photo found in DCIM/Camera or Pictures.\n"))
                self.after(0, lambda: messagebox.showwarning("Not Found", "No recent photo found in DCIM/Camera or Pictures."))
                return

            fname = os.path.basename(latest)
            dest = os.path.join(PULLED_DIR, fname)
            self.after(0, lambda: self.term_log(f"Found latest photo: {latest}\nPulling to {dest}...\n"))

            ok_p, _, err_p = self.adb.pull(latest, dest)
            if ok_p and os.path.isfile(dest):
                self.after(0, lambda: self.term_log(f"Latest photo saved to: {dest}\n"))
                self.after(0, lambda: messagebox.showinfo("Photo Pulled", f"Successfully pulled latest photo to:\n{dest}"))
            else:
                self.after(0, lambda: self.term_log(f"Failed to pull photo: {err_p}\n"))

        threading.Thread(target=photo_worker, daemon=True).start()

    # ==========================================================================
    # Logic: Local Wi-Fi Device Scanner & Universal Super Router
    # ==========================================================================
    def on_scan_network_clicked(self):
        self.lbl_scan_count.configure(text="🔍 Scanning subnet & router...", text_color="#FFD600")
        for widget in self.net_devices_scroll.winfo_children():
            widget.destroy()

        r_ip = self.entry_router_ip.get().strip() if hasattr(self, "entry_router_ip") else self.config.get("router_ip", "192.168.1.1")
        r_user = self.entry_router_user.get().strip() if hasattr(self, "entry_router_user") else self.config.get("router_user", "admin")
        r_pass = self.entry_router_pass.get().strip() if hasattr(self, "entry_router_pass") else self.config.get("router_pass", "")

        def scan_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            is_logged_in, _ = rm.login()
            devices = []

            if is_logged_in:
                # Update telemetry
                try:
                    stat = rm.get_router_status()
                    if stat.get("success"):
                        txt = f"📡 Uptime: {stat['uptime_str']}  |  CPU: {stat['cpu_load']}  |  RAM: {stat['mem_used_mb']} / {stat['mem_total_mb']} MB"
                        self.after(0, lambda t=txt: self.lbl_router_telemetry.configure(text=t, text_color="#00E5FF"))
                except Exception:
                    pass

                # Update radio buttons
                try:
                    radios = rm.get_wifi_radios()
                    if radios.get("success"):
                        r24_on = radios.get("radio_24_enabled", True)
                        r5_on = radios.get("radio_5_enabled", True)
                        self.after(0, lambda: self.btn_radio_24.configure(
                            text=f"2.4GHz Radio [{'ON' if r24_on else 'OFF'}]",
                            fg_color="#1E88E5" if r24_on else "#C62828"
                        ))
                        self.after(0, lambda: self.btn_radio_5.configure(
                            text=f"5GHz Radio [{'ON' if r5_on else 'OFF'}]",
                            fg_color="#1E88E5" if r5_on else "#C62828"
                        ))
                except Exception:
                    pass

                # Get rich devices from router
                try:
                    devices = rm.get_devices_rich()
                except Exception:
                    devices = []

            # Fallback to local ARP/ping sweep if router query yielded no devices
            if not devices:
                try:
                    devices = NetworkScanner.scan()
                except Exception as e:
                    self.after(0, lambda err=str(e): self.lbl_scan_count.configure(text=f"Scan error: {err}", text_color="#FF5252"))
                    return

            def update_ui():
                self.lbl_scan_count.configure(
                    text=f"🟢 {len(devices)} Devices Discovered {'(Router Linked)' if is_logged_in else '(Subnet Scan)'}",
                    text_color="#00E676"
                )
                for d in devices:
                    card = ctk.CTkFrame(self.net_devices_scroll, fg_color="#1A222D", corner_radius=8)
                    card.pack(fill="x", padx=4, pady=4)

                    info_col = ctk.CTkFrame(card, fg_color="transparent")
                    info_col.pack(side="left", fill="both", expand=True, padx=10, pady=8)

                    # Row 1: Hostname & Badges
                    r1 = ctk.CTkFrame(info_col, fg_color="transparent")
                    r1.pack(fill="x")

                    h_name = d.get("hostname") or d.get("vendor", "Device")
                    if h_name == "Unknown Host" or not h_name:
                        h_name = d.get("vendor", "Device")

                    dev_icon = "📺" if "TV" in d.get("type", "") else ("📱" if "Phone" in d.get("type", "") or "Mobile" in d.get("type", "") else ("💻" if "PC" in d.get("type", "") else "📡"))
                    ctk.CTkLabel(
                        r1, text=f"{dev_icon} {h_name}",
                        font=ctk.CTkFont(size=13, weight="bold"), text_color="#FFFFFF"
                    ).pack(side="left")

                    # Badges on right of row 1
                    badges_frame = ctk.CTkFrame(r1, fg_color="transparent")
                    badges_frame.pack(side="right")

                    band = d.get("band", "")
                    if band:
                        band_color = "#FF9100" if "2.4" in band else ("#00E5FF" if "5" in band else "#7C4DFF")
                        ctk.CTkLabel(
                            badges_frame, text=f" {band} ", font=ctk.CTkFont(size=10, weight="bold"),
                            fg_color=band_color, text_color="#000000", corner_radius=4
                        ).pack(side="left", padx=2)

                    ctk.CTkLabel(
                        badges_frame, text=f" {d.get('type', 'Device')} ", font=ctk.CTkFont(size=10, weight="bold"),
                        fg_color="#00B0FF" if d.get("is_gateway") else "#2A324B",
                        text_color="#000000" if d.get("is_gateway") else "#00E676",
                        corner_radius=4
                    ).pack(side="left", padx=2)

                    is_blocked = d.get("blocked", False)
                    block_badge = ctk.CTkLabel(
                        badges_frame, text=" 🚫 INTERNET CUT " if is_blocked else " 🟢 ONLINE ",
                        font=ctk.CTkFont(size=10, weight="bold"),
                        fg_color="#D50000" if is_blocked else "#00C853",
                        text_color="#FFFFFF" if is_blocked else "#000000",
                        corner_radius=4
                    )
                    block_badge.pack(side="left", padx=2)

                    is_vip = d.get("is_vip", False)
                    is_throttled = d.get("is_throttled", False)
                    if is_vip:
                        ctk.CTkLabel(
                            badges_frame, text=" ⭐ VIP MAX ",
                            font=ctk.CTkFont(size=10, weight="bold"),
                            fg_color="#FFD600", text_color="#000000",
                            corner_radius=4
                        ).pack(side="left", padx=2)
                    elif is_throttled:
                        ctk.CTkLabel(
                            badges_frame, text=" 🐌 SHAPED ",
                            font=ctk.CTkFont(size=10, weight="bold"),
                            fg_color="#FF6D00", text_color="#000000",
                            corner_radius=4
                        ).pack(side="left", padx=2)

                    # Row 2: IP, MAC & Vendor
                    ip_val = d.get("ip", "")
                    mac_val = d.get("mac", "")
                    vendor_val = d.get("vendor", "")
                    ctk.CTkLabel(
                        info_col,
                        text=f"IP: {ip_val}   |   MAC: {mac_val}   |   {vendor_val}",
                        font=ctk.CTkFont(size=11), text_color="#90A4AE"
                    ).pack(anchor="w", pady=(2, 0))

                    # Row 3: Action Buttons
                    btn_box = ctk.CTkFrame(card, fg_color="transparent")
                    btn_box.pack(side="right", padx=10, pady=8)

                    # Block / Restore & VIP Acceleration & Throttle buttons (Universal Super Router)
                    if is_logged_in and not d.get("is_gateway"):
                        # VIP Acceleration / Reset Button
                        if is_vip:
                            ctk.CTkButton(
                                btn_box, text="⚖️ Reset VIP", width=75, height=28,
                                font=ctk.CTkFont(size=11, weight="bold"),
                                fg_color="#FFAB00", hover_color="#FFC400", text_color="#000000",
                                command=self.clear_vip_network
                            ).pack(side="left", padx=2)
                        else:
                            ctk.CTkButton(
                                btn_box, text="🚀 VIP Boost", width=80, height=28,
                                font=ctk.CTkFont(size=11, weight="bold"),
                                fg_color="#FF6D00", hover_color="#FF9100", text_color="#000000",
                                command=lambda m=mac_val, ip=ip_val: self.set_device_vip(m, ip)
                            ).pack(side="left", padx=2)

                        # Individual throttle button
                        if is_throttled:
                            ctk.CTkButton(
                                btn_box, text="⚡ Unthrottle", width=80, height=28,
                                font=ctk.CTkFont(size=11),
                                fg_color="#00897B", hover_color="#00BFA5", text_color="#FFFFFF",
                                command=lambda m=mac_val: self.unthrottle_device_action(m)
                            ).pack(side="left", padx=2)
                        elif not is_vip and not is_blocked:
                            ctk.CTkButton(
                                btn_box, text="🐌 Throttle", width=70, height=28,
                                font=ctk.CTkFont(size=11),
                                fg_color="#4E342E", hover_color="#6D4C41", text_color="#FFE0B2",
                                command=lambda m=mac_val, ip=ip_val: self.throttle_device_action(m, ip)
                            ).pack(side="left", padx=2)

                        if is_blocked:
                            ctk.CTkButton(
                                btn_box, text="✅ Restore", width=75, height=28,
                                font=ctk.CTkFont(size=11, weight="bold"),
                                fg_color="#00C853", hover_color="#00E676", text_color="#000000",
                                command=lambda m=mac_val: self.unblock_device(m)
                            ).pack(side="left", padx=2)
                        else:
                            ctk.CTkButton(
                                btn_box, text="🚫 Cut Internet", width=95, height=28,
                                font=ctk.CTkFont(size=11, weight="bold"),
                                fg_color="#C62828", hover_color="#D32F2F", text_color="#FFFFFF",
                                command=lambda m=mac_val, ip=ip_val: self.block_device(m, ip)
                            ).pack(side="left", padx=2)

                    # Wake-on-LAN (WOL)
                    if mac_val and not d.get("is_gateway"):
                        ctk.CTkButton(
                            btn_box, text="⚡ WOL", width=60, height=28,
                            font=ctk.CTkFont(size=11), fg_color="#4527A0", hover_color="#512DA8",
                            command=lambda m=mac_val: self.send_wol(m)
                        ).pack(side="left", padx=2)

                    # Deep Port Scan
                    ctk.CTkButton(
                        btn_box, text="🔍 Ports", width=65, height=28,
                        font=ctk.CTkFont(size=11), fg_color="#37474F", hover_color="#455A64",
                        command=lambda ip=ip_val: self.scan_device_ports(ip)
                    ).pack(side="left", padx=2)

                    # Ping
                    ctk.CTkButton(
                        btn_box, text="📡 Ping", width=60, height=28,
                        font=ctk.CTkFont(size=11), fg_color="#263238", hover_color="#37474F",
                        command=lambda ip=ip_val: self.ping_target_device(ip)
                    ).pack(side="left", padx=2)

                    # Smart TV Cast (DIAL)
                    if "TV" in d.get("type", "") or "Google" in vendor_val:
                        ctk.CTkButton(
                            btn_box, text="📺 Cast", width=60, height=28,
                            font=ctk.CTkFont(size=11, weight="bold"), fg_color="#E65100", hover_color="#F57C00",
                            command=lambda ip=ip_val: self.cast_to_device(ip)
                        ).pack(side="left", padx=2)

                    # ADB target setter
                    ctk.CTkButton(
                        btn_box, text="⚡ Set ADB", width=75, height=28,
                        font=ctk.CTkFont(size=11), fg_color="#1E88E5", hover_color="#2196F3",
                        command=lambda ip=ip_val: self.set_adb_target_ip(ip)
                    ).pack(side="left", padx=2)

            self.after(0, update_ui)

        threading.Thread(target=scan_worker, daemon=True).start()

    def block_device(self, mac, ip):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        if not messagebox.askyesno(
            "Cut Internet Confirmation",
            f"Are you sure you want to CUT internet access for device ({mac} / {ip})?\n\n"
            "This applies real-time DROP firewall rules on the router.\n"
            "The device stays connected to Wi-Fi but will have ZERO internet access.\n"
            "Other network users are completely unaffected!"
        ):
            return

        def b_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.block_device(mac, ip)
                self.after(0, lambda: messagebox.showinfo("Internet Cut", res.get("message", "Device blocked.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"Router auth failed: {msg}"))

        threading.Thread(target=b_worker, daemon=True).start()

    def unblock_device(self, mac):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        def ub_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.unblock_device(mac)
                self.after(0, lambda: messagebox.showinfo("Internet Restored", res.get("message", "Device unblocked.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"Router auth failed: {msg}"))

        threading.Thread(target=ub_worker, daemon=True).start()

    def send_wol(self, mac):
        ok, msg = NonAdbDeviceController.wake_on_lan(mac)
        if ok:
            messagebox.showinfo("Wake-on-LAN", f"⚡ WOL Magic Packet dispatched to {mac}!\n\nIf the TV/PC supports Wake-on-LAN/Wake-on-WLAN, it will wake up from sleep.")
        else:
            messagebox.showerror("WOL Error", msg)

    def scan_device_ports(self, ip):
        def p_worker():
            open_ports = NonAdbDeviceController.deep_port_scan(ip)
            def show_res():
                top = ctk.CTkToplevel(self)
                top.title(f"Port Scan: {ip}")
                top.geometry("480x420")
                top.transient(self)

                ctk.CTkLabel(
                    top, text=f"🔍 Deep Port Scan: {ip}",
                    font=ctk.CTkFont(size=14, weight="bold"), text_color="#00E5FF"
                ).pack(padx=14, pady=(12, 6), anchor="w")

                scroll = ctk.CTkScrollableFrame(top, fg_color="#141923", corner_radius=8)
                scroll.pack(fill="both", expand=True, padx=14, pady=8)

                if open_ports:
                    for p, sname in open_ports:
                        row = ctk.CTkFrame(scroll, fg_color="#1A222D", corner_radius=6)
                        row.pack(fill="x", pady=3, padx=2)

                        ctk.CTkLabel(
                            row, text=f"Port {p} ({sname})",
                            font=ctk.CTkFont(size=12, weight="bold"), text_color="#00E676"
                        ).pack(side="left", padx=10, pady=8)

                        # Quick action for relevant ports
                        if p == 5555:
                            ctk.CTkButton(
                                row, text="Connect ADB", width=95, height=26,
                                fg_color="#1E88E5", hover_color="#2196F3",
                                command=lambda ip_t=ip: [top.destroy(), self.set_adb_target_ip(ip_t)]
                            ).pack(side="right", padx=8)
                        elif p in (80, 443):
                            proto = "https" if p == 443 else "http"
                            ctk.CTkButton(
                                row, text="Open Web", width=85, height=26,
                                fg_color="#37474F", hover_color="#455A64",
                                command=lambda pr=proto, ip_t=ip: os.system(f"start {pr}://{ip_t}")
                            ).pack(side="right", padx=8)
                        elif p == 8008:
                            ctk.CTkButton(
                                row, text="Cast YouTube", width=95, height=26,
                                fg_color="#E65100", hover_color="#F57C00",
                                command=lambda ip_t=ip: self.cast_to_device(ip_t)
                            ).pack(side="right", padx=8)
                else:
                    ctk.CTkLabel(
                        scroll, text="No standard common ports open or device firewall active.",
                        font=ctk.CTkFont(size=12), text_color="#90A4AE"
                    ).pack(padx=10, pady=16)

            self.after(0, show_res)

        threading.Thread(target=p_worker, daemon=True).start()

    def ping_target_device(self, ip):
        def ping_worker():
            p_res = NonAdbDeviceController.ping_device(ip)
            def show():
                if p_res.get("alive"):
                    messagebox.showinfo(
                        "Ping Result",
                        f"Target: {ip}\nStatus: ALIVE 🟢\nLatency: {p_res.get('latency_ms')} ms\nPacket Loss: {p_res.get('packet_loss_pct')}%"
                    )
                else:
                    messagebox.showwarning(
                        "Ping Result",
                        f"Target: {ip}\nStatus: UNREACHABLE 🔴\nPacket Loss: 100%"
                    )
            self.after(0, show)
        threading.Thread(target=ping_worker, daemon=True).start()

    def cast_to_device(self, ip):
        vid_id = simpledialog.askstring(
            "Smart TV DIAL Launcher",
            f"Launch video on Smart TV ({ip}) without ADB:\n\nEnter YouTube Video ID (e.g. dQw4w9WgXcQ):",
            initialvalue="dQw4w9WgXcQ"
        )
        if not vid_id:
            return
        ok, msg = NonAdbDeviceController.smart_tv_dial_launch(ip, "YouTube", vid_id.strip())
        if ok:
            messagebox.showinfo("Smart TV Cast", f"📺 Media launch request dispatched!\n{msg}")
        else:
            messagebox.showerror("Cast Error", f"Failed to launch on Smart TV:\n{msg}")

    def on_toggle_radio(self, band):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        btn = self.btn_radio_24 if band == "2.4g" else self.btn_radio_5
        cur_text = btn.cget("text")
        cur_enabled = "[ON]" in cur_text
        target_state = not cur_enabled

        if not messagebox.askyesno(
            "Confirm Wi-Fi Radio Toggle",
            f"Are you sure you want to turn {'OFF' if cur_enabled else 'ON'} the {band.upper()} Wi-Fi Radio?\n"
            f"Devices connected on {band.upper()} will be disconnected!"
        ):
            return

        def r_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.set_wifi_radio(band=band, enabled=target_state)
                self.after(0, lambda: messagebox.showinfo("Radio Updated", res.get("message", "Updated")))
                self.after(500, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"Router auth failed: {msg}"))

        threading.Thread(target=r_worker, daemon=True).start()

    def on_wps_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        def wps_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.trigger_wps()
                self.after(0, lambda: messagebox.showinfo("WPS Activated", "⚡ WPS Push-Button pairing activated for 2 minutes!\nPress WPS on your Smart TV, printer, or phone now."))
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"Router auth failed: {msg}"))

        threading.Thread(target=wps_worker, daemon=True).start()

    def on_manage_port_forwarding_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        top = ctk.CTkToplevel(self)
        top.title("WAN Port Forwarding (Virtual Server / DNAT)")
        top.geometry("640x520")
        top.transient(self)

        ctk.CTkLabel(
            top, text="🔀 WAN Port Forwarding Manager",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#00E5FF"
        ).pack(padx=14, pady=(12, 4), anchor="w")

        rules_scroll = ctk.CTkScrollableFrame(top, fg_color="#141923", corner_radius=8, height=280)
        rules_scroll.pack(fill="both", expand=True, padx=14, pady=6)

        def load_rules():
            for w in rules_scroll.winfo_children():
                w.destroy()
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if not ok:
                ctk.CTkLabel(rules_scroll, text=f"Router login failed: {msg}", text_color="#FF5252").pack(pady=10)
                return
            rules = rm.get_port_forwards()
            if not rules:
                ctk.CTkLabel(rules_scroll, text="No custom port forwarding rules configured.", text_color="#90A4AE").pack(pady=10)
                return
            for rule in rules:
                rf = ctk.CTkFrame(rules_scroll, fg_color="#1A222D", corner_radius=6)
                rf.pack(fill="x", pady=3, padx=2)

                desc = f"🏷 {rule['name']}  |  {rule['proto'].upper()}  |  WAN :{rule['src_dport']} -> {rule['dest_ip']}:{rule['dest_port']}"
                ctk.CTkLabel(rf, text=desc, font=ctk.CTkFont(size=11), text_color="#FFFFFF").pack(side="left", padx=10, pady=8)

                sec = rule["section"]
                ctk.CTkButton(
                    rf, text="🗑 Delete", width=65, height=26, fg_color="#C62828", hover_color="#D32F2F",
                    command=lambda s=sec: delete_rule(s)
                ).pack(side="right", padx=8)

        def delete_rule(sec):
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            rm.login()
            rm.delete_port_forward(sec)
            load_rules()

        # Add Rule Form
        add_box = ctk.CTkFrame(top, fg_color="#1A222D", corner_radius=8)
        add_box.pack(fill="x", padx=14, pady=(4, 12))

        ctk.CTkLabel(add_box, text="+ Add Port Forwarding Rule:", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        f_row = ctk.CTkFrame(add_box, fg_color="transparent")
        f_row.pack(fill="x", padx=6, pady=4)

        entry_name = ctk.CTkEntry(f_row, placeholder_text="Rule Name (e.g. Scrcpy)", width=120, height=28, font=ctk.CTkFont(size=11))
        entry_name.pack(side="left", padx=2)

        entry_wan_port = ctk.CTkEntry(f_row, placeholder_text="WAN Port", width=70, height=28, font=ctk.CTkFont(size=11))
        entry_wan_port.pack(side="left", padx=2)

        entry_lan_ip = ctk.CTkEntry(f_row, placeholder_text="LAN IP (e.g. 192.168.1.74)", width=140, height=28, font=ctk.CTkFont(size=11))
        entry_lan_ip.pack(side="left", padx=2)

        entry_lan_port = ctk.CTkEntry(f_row, placeholder_text="LAN Port", width=70, height=28, font=ctk.CTkFont(size=11))
        entry_lan_port.pack(side="left", padx=2)

        def do_add_rule():
            n = entry_name.get().strip()
            wp = entry_wan_port.get().strip()
            lip = entry_lan_ip.get().strip()
            lp = entry_lan_port.get().strip() or wp
            if not wp or not lip:
                messagebox.showwarning("Incomplete", "Please specify WAN Port and LAN IP.")
                return
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            rm.login()
            res = rm.add_port_forward(n or f"Rule_{wp}", "tcp udp", wp, lip, lp)
            messagebox.showinfo("Result", res.get("message"))
            load_rules()

        btn_add = ctk.CTkButton(
            f_row, text="+ Add", width=70, height=28, fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold", size=11), command=do_add_rule
        )
        btn_add.pack(side="left", padx=4)

        threading.Thread(target=load_rules, daemon=True).start()

    def on_manage_static_leases_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        top = ctk.CTkToplevel(self)
        top.title("Static IP DHCP Reservations (MAC Binding)")
        top.geometry("640x520")
        top.transient(self)

        ctk.CTkLabel(
            top, text="📌 Static IP DHCP Reservations",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#00E5FF"
        ).pack(padx=14, pady=(12, 4), anchor="w")

        leases_scroll = ctk.CTkScrollableFrame(top, fg_color="#141923", corner_radius=8, height=280)
        leases_scroll.pack(fill="both", expand=True, padx=14, pady=6)

        def load_leases():
            for w in leases_scroll.winfo_children():
                w.destroy()
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if not ok:
                ctk.CTkLabel(leases_scroll, text=f"Router login failed: {msg}", text_color="#FF5252").pack(pady=10)
                return
            leases = rm.get_static_leases()
            if not leases:
                ctk.CTkLabel(leases_scroll, text="No static DHCP reservations configured.", text_color="#90A4AE").pack(pady=10)
                return
            for l in leases:
                lf = ctk.CTkFrame(leases_scroll, fg_color="#1A222D", corner_radius=6)
                lf.pack(fill="x", pady=3, padx=2)

                desc = f"🏷 {l['name']}   |   MAC: {l['mac']}   ->   Static IP: {l['ip']}"
                ctk.CTkLabel(lf, text=desc, font=ctk.CTkFont(size=11), text_color="#FFFFFF").pack(side="left", padx=10, pady=8)

                sec = l["section"]
                ctk.CTkButton(
                    lf, text="🗑 Delete", width=65, height=26, fg_color="#C62828", hover_color="#D32F2F",
                    command=lambda s=sec: delete_lease(s)
                ).pack(side="right", padx=8)

        def delete_lease(sec):
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            rm.login()
            rm.delete_static_lease(sec)
            load_leases()

        # Add Lease Form
        add_box = ctk.CTkFrame(top, fg_color="#1A222D", corner_radius=8)
        add_box.pack(fill="x", padx=14, pady=(4, 12))

        ctk.CTkLabel(add_box, text="+ Bind MAC to Static IP:", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        f_row = ctk.CTkFrame(add_box, fg_color="transparent")
        f_row.pack(fill="x", padx=6, pady=4)

        entry_name = ctk.CTkEntry(f_row, placeholder_text="Device Name", width=110, height=28, font=ctk.CTkFont(size=11))
        entry_name.pack(side="left", padx=2)

        entry_mac = ctk.CTkEntry(f_row, placeholder_text="MAC (AA:BB:CC:...)", width=140, height=28, font=ctk.CTkFont(size=11))
        entry_mac.pack(side="left", padx=2)

        entry_ip = ctk.CTkEntry(f_row, placeholder_text="Static IP (192.168.1.X)", width=140, height=28, font=ctk.CTkFont(size=11))
        entry_ip.pack(side="left", padx=2)

        def do_add_lease():
            n = entry_name.get().strip() or "Client"
            m = entry_mac.get().strip()
            ip_val = entry_ip.get().strip()
            if not m or not ip_val:
                messagebox.showwarning("Incomplete", "Please specify MAC address and Static IP.")
                return
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            rm.login()
            res = rm.add_static_lease(n, m, ip_val)
            messagebox.showinfo("Result", res.get("message"))
            load_leases()

        btn_add = ctk.CTkButton(
            f_row, text="+ Bind", width=70, height=28, fg_color="#00C853", hover_color="#00E676", text_color="#000000",
            font=ctk.CTkFont(weight="bold", size=11), command=do_add_lease
        )
        btn_add.pack(side="left", padx=4)

        threading.Thread(target=load_leases, daemon=True).start()

    def set_device_vip(self, mac, ip):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        rate = simpledialog.askstring(
            "🚀 VIP Speed Acceleration",
            f"Set VIP MAX Speed Priority for:\nDevice: {mac} ({ip})\n\n"
            "This applies DSCP Expedited Forwarding (EF) for this device,\n"
            "and shapes/throttles all other devices on the network.\n\n"
            "Enter packet rate limit for other devices:\n"
            "- 50/sec  : Extreme (Max possible speed to VIP, others 200-500 Kbps)\n"
            "- 150/sec : Moderate (Recommended - smooth browsing for others)\n"
            "- 350/sec : Gentle (Mild priority)",
            initialvalue="150/sec"
        )
        if not rate:
            return

        def vip_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.set_vip_priority(mac, ip, rate.strip())
                self.after(0, lambda: messagebox.showinfo("VIP Acceleration Active", res.get("message", "VIP enabled.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Router Auth Error", msg))

        threading.Thread(target=vip_worker, daemon=True).start()

    def clear_vip_network(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        if not messagebox.askyesno(
            "Reset Network Priority",
            "Are you sure you want to disable VIP Acceleration and restore equal speeds for all devices?"
        ):
            return

        def clear_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.clear_vip_priority()
                self.after(0, lambda: messagebox.showinfo("Network Balanced", res.get("message", "VIP cleared.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Router Auth Error", msg))

        threading.Thread(target=clear_worker, daemon=True).start()

    def throttle_device_action(self, mac, ip):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        rate = simpledialog.askstring(
            "🐌 Throttle Device Speed",
            f"Slow down device ({mac} / {ip}):\n\n"
            "Enter packet rate limit (e.g. 50/sec for slow, 100/sec for medium):",
            initialvalue="100/sec"
        )
        if not rate:
            return

        def thr_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.throttle_device(mac, ip, rate.strip())
                self.after(0, lambda: messagebox.showinfo("Device Throttled", res.get("message", "Throttled.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Router Auth Error", msg))

        threading.Thread(target=thr_worker, daemon=True).start()

    def unthrottle_device_action(self, mac):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        def unthr_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.unthrottle_device(mac)
                self.after(0, lambda: messagebox.showinfo("Device Restored", res.get("message", "Unthrottled.")))
                self.after(200, self.on_scan_network_clicked)
            else:
                self.after(0, lambda: messagebox.showerror("Router Auth Error", msg))

        threading.Thread(target=unthr_worker, daemon=True).start()

    def on_manage_vip_qos_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        top = ctk.CTkToplevel(self)
        top.title("🚀 VIP Turbo Speed Acceleration & Bandwidth QoS")
        top.geometry("680x560")
        top.transient(self)

        ctk.CTkLabel(
            top, text="🚀 VIP Turbo Speed Acceleration & Bandwidth QoS",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#FFD600"
        ).pack(padx=14, pady=(12, 4), anchor="w")

        status_box = ctk.CTkFrame(top, fg_color="#141923", corner_radius=8)
        status_box.pack(fill="x", padx=14, pady=6)

        lbl_vip_status = ctk.CTkLabel(
            status_box, text="Checking VIP Status...",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#00E5FF"
        )
        lbl_vip_status.pack(padx=12, pady=10, anchor="w")

        def refresh_qos_modal():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, _ = rm.login()
            if not ok:
                lbl_vip_status.configure(text="❌ Router Login Failed. Check credentials in Network tab.", text_color="#FF5252")
                return
            vip_info = rm.get_vip_status()
            if vip_info.get("vip_active"):
                lbl_vip_status.configure(
                    text=f"⭐ ACTIVE VIP: {vip_info.get('vip_mac')} ({vip_info.get('vip_ip') or 'All IPs'})\n"
                         f"⚡ Priority: Expedited Forwarding (EF) Max Line Speed\n"
                         f"🐌 Others Throttled to: {vip_info.get('throttle_rate', '150/sec')}",
                    text_color="#FFD600"
                )
                btn_reset_vip.configure(state="normal")
            else:
                lbl_vip_status.configure(
                    text="🟢 Equal Speed Mode: No VIP Device Set. All connected devices have balanced bandwidth.",
                    text_color="#00E676"
                )
                btn_reset_vip.configure(state="disabled")

        btn_reset_vip = ctk.CTkButton(
            status_box, text="⚖️ Disable VIP & Restore Equal Speeds", fg_color="#FF8F00", hover_color="#FFA000",
            text_color="#000000", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: [self.clear_vip_network(), top.after(400, refresh_qos_modal)]
        )
        btn_reset_vip.pack(anchor="w", padx=12, pady=(0, 10))

        # Setup VIP Box
        set_box = ctk.CTkFrame(top, fg_color="#1A222D", corner_radius=8)
        set_box.pack(fill="x", padx=14, pady=6)

        ctk.CTkLabel(set_box, text="Set VIP Priority on Target Device:", font=ctk.CTkFont(size=11, weight="bold"), text_color="#FFFFFF").pack(anchor="w", padx=10, pady=(8, 2))

        f_row1 = ctk.CTkFrame(set_box, fg_color="transparent")
        f_row1.pack(fill="x", padx=6, pady=4)

        entry_mac = ctk.CTkEntry(f_row1, placeholder_text="MAC (AA:BB:CC:...)", width=150, height=28, font=ctk.CTkFont(size=11))
        entry_mac.pack(side="left", padx=4)

        entry_ip = ctk.CTkEntry(f_row1, placeholder_text="IP (e.g. 192.168.1.74)", width=140, height=28, font=ctk.CTkFont(size=11))
        entry_ip.pack(side="left", padx=4)

        combo_profile = ctk.CTkComboBox(
            f_row1,
            values=["150/sec (Moderate - Recommended)", "50/sec (Extreme - VIP gets 95%)", "350/sec (Gentle Priority)"],
            width=230, height=28, font=ctk.CTkFont(size=11)
        )
        combo_profile.set("150/sec (Moderate - Recommended)")
        combo_profile.pack(side="left", padx=4)

        def do_set_vip():
            m = entry_mac.get().strip()
            ip_val = entry_ip.get().strip()
            if not m:
                messagebox.showwarning("Input Required", "Please enter device MAC address.")
                return
            prof_raw = combo_profile.get()
            rate = "150/sec"
            if "50/sec" in prof_raw:
                rate = "50/sec"
            elif "350/sec" in prof_raw:
                rate = "350/sec"

            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.set_vip_priority(m, ip_val, rate)
                messagebox.showinfo("VIP Acceleration Enabled", res.get("message"))
                refresh_qos_modal()
                self.on_scan_network_clicked()
            else:
                messagebox.showerror("Error", msg)

        btn_act_vip = ctk.CTkButton(
            set_box, text="🚀 Activate VIP Acceleration", height=30, fg_color="#FF6D00", hover_color="#FF9100",
            text_color="#000000", font=ctk.CTkFont(size=11, weight="bold"), command=do_set_vip
        )
        btn_act_vip.pack(fill="x", padx=10, pady=(4, 10))

        # Individual Throttle Box
        thr_box = ctk.CTkFrame(top, fg_color="#1A222D", corner_radius=8)
        thr_box.pack(fill="x", padx=14, pady=6)

        ctk.CTkLabel(thr_box, text="Slow Down / Throttle Specific Device:", font=ctk.CTkFont(size=11, weight="bold"), text_color="#FFFFFF").pack(anchor="w", padx=10, pady=(8, 2))

        f_row2 = ctk.CTkFrame(thr_box, fg_color="transparent")
        f_row2.pack(fill="x", padx=6, pady=(4, 10))

        entry_t_mac = ctk.CTkEntry(f_row2, placeholder_text="MAC Address", width=150, height=28, font=ctk.CTkFont(size=11))
        entry_t_mac.pack(side="left", padx=4)

        entry_t_ip = ctk.CTkEntry(f_row2, placeholder_text="IP (optional)", width=130, height=28, font=ctk.CTkFont(size=11))
        entry_t_ip.pack(side="left", padx=4)

        entry_t_rate = ctk.CTkEntry(f_row2, placeholder_text="Rate (100/sec)", width=90, height=28, font=ctk.CTkFont(size=11))
        entry_t_rate.insert(0, "100/sec")
        entry_t_rate.pack(side="left", padx=4)

        def do_throttle():
            m = entry_t_mac.get().strip()
            ip_val = entry_t_ip.get().strip()
            r_val = entry_t_rate.get().strip() or "100/sec"
            if not m:
                messagebox.showwarning("Input Required", "Please enter device MAC address to throttle.")
                return
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.throttle_device(m, ip_val, r_val)
                messagebox.showinfo("Device Throttled", res.get("message"))
                self.on_scan_network_clicked()
            else:
                messagebox.showerror("Error", msg)

        def do_unthrottle():
            m = entry_t_mac.get().strip()
            if not m:
                messagebox.showwarning("Input Required", "Please enter device MAC address to unthrottle.")
                return
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.unthrottle_device(m)
                messagebox.showinfo("Device Unthrottled", res.get("message"))
                self.on_scan_network_clicked()
            else:
                messagebox.showerror("Error", msg)

        btn_do_thr = ctk.CTkButton(
            f_row2, text="🐌 Throttle", width=75, height=28, fg_color="#C62828", hover_color="#D32F2F",
            font=ctk.CTkFont(size=11, weight="bold"), command=do_throttle
        )
        btn_do_thr.pack(side="left", padx=3)

        btn_do_unthr = ctk.CTkButton(
            f_row2, text="⚡ Free", width=65, height=28, fg_color="#00897B", hover_color="#00BFA5",
            font=ctk.CTkFont(size=11, weight="bold"), command=do_unthrottle
        )
        btn_do_unthr.pack(side="left", padx=3)

        threading.Thread(target=refresh_qos_modal, daemon=True).start()

    def set_adb_target_ip(self, ip):
        self.entry_ip.delete(0, "end")
        self.entry_ip.insert(0, ip)
        self.on_connect_clicked()

    def toggle_router_pass_visibility(self):
        cur = self.entry_router_pass.cget("show")
        self.entry_router_pass.configure(show="" if cur == "*" else "*")

    def on_router_login_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        self.config["router_ip"] = r_ip
        self.config["router_user"] = r_user
        self.config["router_pass"] = r_pass
        save_config(self.config)

        self.lbl_current_wifi.configure(text="Authenticating with router...", text_color="#FFD600")

        def login_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                w_info = rm.get_wifi_settings()
                def show_wifi():
                    if w_info.get("success"):
                        w2_ssid = w_info.get("ssid_24", "-")
                        w2_key = w_info.get("key_24", "-")
                        w5_ssid = w_info.get("ssid_5", "-")
                        w5_key = w_info.get("key_5", "-")
                        info_txt = f"2.4G: '{w2_ssid}' (Key: {w2_key})  |  5G: '{w5_ssid}' (Key: {w5_key})"
                        self.lbl_current_wifi.configure(text=info_txt, text_color="#00E676")
                        if w2_ssid and w2_ssid != "Not Found":
                            self.entry_new_ssid.delete(0, "end")
                            self.entry_new_ssid.insert(0, w2_ssid)
                        if w2_key and w2_key != "Not Found":
                            self.entry_new_wifi_pass.delete(0, "end")
                            self.entry_new_wifi_pass.insert(0, w2_key)
                        messagebox.showinfo("Router Connected", f"Successfully authenticated with router!\n{msg}\n\nCurrent Wi-Fi:\n2.4GHz: {w2_ssid}\n5GHz: {w5_ssid}")
                    else:
                        self.lbl_current_wifi.configure(text=w_info.get("error", "Error reading Wi-Fi"), text_color="#FF5252")

                    # Trigger full device discovery & telemetry refresh
                    self.on_scan_network_clicked()

                self.after(0, show_wifi)
            else:
                self.after(0, lambda: self.lbl_current_wifi.configure(text=f"Login failed: {msg}", text_color="#FF5252"))
                self.after(0, lambda: messagebox.showerror("Login Failed", f"Could not authenticate with router:\n{msg}"))

        threading.Thread(target=login_worker, daemon=True).start()

    def on_save_wifi_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()
        new_ssid = self.entry_new_ssid.get().strip()
        new_pass = self.entry_new_wifi_pass.get().strip()

        if not new_ssid or not new_pass:
            messagebox.showwarning("Warning", "Please provide both new SSID and Password.")
            return

        if len(new_pass) < 8:
            messagebox.showwarning("Warning", "Wi-Fi password must be at least 8 characters long.")
            return

        confirm = messagebox.askyesno(
            "Confirm Wi-Fi Change",
            f"Are you sure you want to update Wi-Fi credentials on the router?\n\nNew SSID: {new_ssid}\nNew Password: {new_pass}\n\nDevices will need to reconnect with the new password!"
        )
        if not confirm:
            return

        self.lbl_current_wifi.configure(text="Applying new Wi-Fi credentials to router flash...", text_color="#FFD600")

        def save_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                res = rm.set_wifi_settings(new_ssid, new_pass, band="both")
                def done():
                    if res.get("success"):
                        self.lbl_current_wifi.configure(text=f"Updated to SSID: {new_ssid}!", text_color="#00E676")
                        messagebox.showinfo("Success", res.get("message"))
                    else:
                        self.lbl_current_wifi.configure(text=res.get("error", "Update failed"), text_color="#FF5252")
                        messagebox.showerror("Error", res.get("error"))
                self.after(0, done)
            else:
                self.after(0, lambda: messagebox.showerror("Login Error", f"Router authentication failed: {msg}"))

        threading.Thread(target=save_worker, daemon=True).start()

    def on_reboot_router_clicked(self):
        r_ip = self.entry_router_ip.get().strip()
        r_user = self.entry_router_user.get().strip()
        r_pass = self.entry_router_pass.get().strip()

        if not messagebox.askyesno("Confirm Reboot", f"Are you sure you want to reboot the router ({r_ip})?"):
            return

        def reb_worker():
            rm = UniversalRouterManager(ip=r_ip, user=r_user, password=r_pass)
            ok, msg = rm.login()
            if ok:
                rm.reboot()
                self.after(0, lambda: messagebox.showinfo("Rebooting", f"Router {r_ip} is now rebooting..."))
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"Failed to login to router: {msg}"))

        threading.Thread(target=reb_worker, daemon=True).start()


# ==============================================================================
# Main Entry Point
# ==============================================================================
if __name__ == "__main__":
    app = TVCommanderApp()
    app.mainloop()
