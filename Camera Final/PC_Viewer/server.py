#!/usr/bin/env python3
"""
Home CCTV Admin - Multi-Camera PC Dashboard Backend
Zero external dependencies (pure Python 3 stdlib).
Proxies local & WAN (loca.lt) HomeCctvCam feeds with automatic PIN & tunnel-bypass headers.
"""

import json
import os
import re
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAMERAS_FILE = os.path.join(BASE_DIR, "cameras.json")
DISCOVERED_FILE = os.path.join(BASE_DIR, "discovered.json")
SYNC_CONFIG_FILE = os.path.join(BASE_DIR, "sync_config.json")
SNAPSHOTS_DIR = os.path.join(BASE_DIR, "snapshots")
DEFAULT_SYNC_CODE = "226462darshil"
os.makedirs(SNAPSHOTS_DIR, exist_ok=True)

PORT = 9090
LOCK = threading.Lock()


def load_cameras():
    with LOCK:
        if not os.path.isfile(CAMERAS_FILE):
            return []
        try:
            with open(CAMERAS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []


def save_cameras(cams):
    with LOCK:
        with open(CAMERAS_FILE, "w", encoding="utf-8") as f:
            json.dump(cams, f, indent=2)


def normalize_url(raw_url):
    u = raw_url.strip()
    if not u.startswith("http://") and not u.startswith("https://"):
        u = "http://" + u
    parsed = urllib.parse.urlparse(u)
    base = f"{parsed.scheme}://{parsed.netloc}"
    qs = urllib.parse.parse_qs(parsed.query)
    pin = qs.get("pin", [""])[0]
    return base.rstrip("/"), pin


def make_ssl_context():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def open_upstream(cam, path_and_query, timeout=10):
    base = cam["url"].rstrip("/")
    pin = cam.get("pin", "").strip()
    sep = "&" if "?" in path_and_query else "?"
    full_url = f"{base}{path_and_query}"
    if pin:
        full_url = f"{full_url}{sep}pin={urllib.parse.quote(pin)}"

    req = urllib.request.Request(full_url)
    req.add_header("User-Agent", "HomeCctvAdmin/1.0")
    req.add_header("bypass-tunnel-reminder", "true")
    if pin:
        req.add_header("Cookie", f"cctv_pin={pin}")

    return urllib.request.urlopen(req, timeout=timeout, context=make_ssl_context())


def get_camera_by_id(cam_id):
    for c in load_cameras():
        if c.get("id") == cam_id:
            return c
    return None


class AdminHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass  # Keep console clean

    def send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            index_path = os.path.join(BASE_DIR, "index.html")
            with open(index_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/cameras":
            self.send_json(200, {
                "cameras": load_cameras(),
                "discovered": load_discovered(),
                "sync_code": load_sync_code()
            })
            return

        if path == "/api/sync":
            qs = urllib.parse.parse_qs(parsed.query)
            code = (qs.get("code", [""])[0] or load_sync_code()).strip() or DEFAULT_SYNC_CODE
            save_sync_code(code)
            synced, err = sync_phones_from_ntfy(code)
            if err:
                self.send_json(502, {"error": err})
            else:
                self.send_json(200, {
                    "ok": True,
                    "synced": synced,
                    "discovered": load_discovered(),
                    "cameras": load_cameras()
                })
            return

        if path == "/api/adb_scan":
            found = scan_adb_for_cctv()
            self.send_json(200, {"found": found})
            return

        # Proxy endpoints: /proxy/<cam_id>/<subpath>
        m = re.match(r"^/proxy/([^/]+)(/.*)$", path)
        if m:
            cam_id = m.group(1)
            subpath = m.group(2)
            if parsed.query:
                subpath += "?" + parsed.query
            cam = get_camera_by_id(cam_id)
            if not cam:
                self.send_json(404, {"error": "Camera not found"})
                return
            self.proxy_request(cam, subpath)
            return

        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/cameras":
            try:
                data = self.read_json_body()
                name = (data.get("name") or "Phone Cam").strip()
                raw_url = (data.get("url") or "").strip()
                pin = (data.get("pin") or "").strip()
                if not raw_url:
                    self.send_json(400, {"error": "URL is required"})
                    return
                clean_url, url_pin = normalize_url(raw_url)
                final_pin = pin or url_pin

                cams = load_cameras()
                cam_id = f"cam_{int(time.time() * 1000)}"
                new_cam = {
                    "id": cam_id,
                    "name": name,
                    "url": clean_url,
                    "pin": final_pin,
                }
                cams.append(new_cam)
                save_cameras(cams)
                self.send_json(200, {"ok": True, "camera": new_cam})
            except Exception as e:
                self.send_json(500, {"error": str(e)})
            return

        if path == "/api/connect_discovered":
            data = self.read_json_body()
            sync_key = data.get("sync_key")
            dev = next((d for d in load_discovered() if d.get("sync_key") == sync_key), None)
            if not dev:
                self.send_json(404, {"error": "Device not found"})
                return
            best_url = dev.get("wan_url") or dev.get("local_url")
            cams = load_cameras()
            existing = next((c for c in cams if c.get("sync_key") == sync_key), None)
            if existing:
                existing["name"] = dev["device"]
                existing["url"] = best_url
                existing["local_url"] = dev.get("local_url", "")
                existing["wan_url"] = dev.get("wan_url", "")
                existing["pin"] = dev.get("pin", "")
            else:
                cams.append({
                    "id": f"sync_{abs(hash(sync_key))}",
                    "sync_key": sync_key,
                    "name": dev["device"],
                    "url": best_url,
                    "local_url": dev.get("local_url", ""),
                    "wan_url": dev.get("wan_url", ""),
                    "pin": dev.get("pin", ""),
                })
            save_cameras(cams)
            self.send_json(200, {"ok": True, "cameras": cams})
            return

        if path == "/api/cameras/delete":
            data = self.read_json_body()
            cam_id = data.get("id")
            cams = [c for c in load_cameras() if c.get("id") != cam_id]
            save_cameras(cams)
            self.send_json(200, {"ok": True})
            return

        self.send_json(404, {"error": "Not found"})

    def proxy_request(self, cam, subpath):
        is_pcm = subpath.startswith("/audio.pcm")
        is_stream = subpath.startswith("/video.mjpg") or subpath.startswith("/audio.wav") or is_pcm
        timeout = 30 if is_stream else 8
        try:
            resp = open_upstream(cam, subpath, timeout=timeout)
            self.send_response(resp.status)
            ct = resp.headers.get("Content-Type", "application/octet-stream")
            self.send_header("Content-Type", ct)
            self.send_header("Cache-Control", "no-cache, no-store")
            if subpath.startswith("/shot.jpg"):
                ts = int(time.time())
                snap_file = os.path.join(SNAPSHOTS_DIR, f"{cam['name'].replace(' ', '_')}_{ts}.jpg")
                img_bytes = resp.read()
                with open(snap_file, "wb") as f:
                    f.write(img_bytes)
                self.send_header("Content-Length", str(len(img_bytes)))
                self.end_headers()
                self.wfile.write(img_bytes)
                resp.close()
                return

            if not is_stream:
                body = resp.read()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                resp.close()
                return

            self.send_header("Connection", "close")
            self.end_headers()
            read_size = 640 if is_pcm else 8192
            while True:
                chunk = resp.read(read_size)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:
            try:
                self.send_json(502, {"error": str(e)})
            except Exception:
                pass


def load_sync_code():
    if not os.path.isfile(SYNC_CONFIG_FILE):
        return DEFAULT_SYNC_CODE
    try:
        with open(SYNC_CONFIG_FILE, "r", encoding="utf-8") as f:
            c = json.load(f).get("sync_code", "").strip()
            return c or DEFAULT_SYNC_CODE
    except Exception:
        return DEFAULT_SYNC_CODE


def save_sync_code(code):
    with open(SYNC_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"sync_code": code}, f, indent=2)


def load_discovered():
    if not os.path.isfile(DISCOVERED_FILE):
        return []
    try:
        with open(DISCOVERED_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_discovered(devs):
    with open(DISCOVERED_FILE, "w", encoding="utf-8") as f:
        json.dump(devs, f, indent=2)


def sync_phones_from_ntfy(raw_code):
    code = re.sub(r"[^a-zA-Z0-9_-]", "", raw_code.strip())
    if not code:
        return [], "Invalid sync code"
    try:
        url = f"https://ntfy.sh/{code}/json?poll=1&since=24h"
        req = urllib.request.Request(url, headers={"User-Agent": "HomeCctvAdmin/1.0"})
        with urllib.request.urlopen(req, timeout=10, context=make_ssl_context()) as resp:
            raw = resp.read().decode("utf-8", errors="replace")

        latest_by_key = {}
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
                local_url = msg.get("local_url") or ""
                wan_url = msg.get("wan_url") or ""
                key = f"{dev}|{local_url}"
                ts = msg.get("ts") or evt.get("time", 0)
                if key not in latest_by_key or ts >= latest_by_key[key]["ts"]:
                    latest_by_key[key] = {
                        "sync_key": key,
                        "device": dev,
                        "local_url": local_url,
                        "wan_url": wan_url,
                        "unlock_ip": msg.get("unlock_ip", ""),
                        "pin": str(msg.get("pin", "")),
                        "ts": ts,
                    }
            except Exception:
                continue

        discovered_list = list(latest_by_key.values())
        save_discovered(discovered_list)

        # Refresh URL/PIN for any already-connected cameras in the grid
        cams = load_cameras()
        changed = False
        for c in cams:
            info = latest_by_key.get(c.get("sync_key"))
            if info:
                c["name"] = info["device"]
                c["url"] = info["wan_url"] or info["local_url"]
                c["local_url"] = info["local_url"]
                c["wan_url"] = info["wan_url"]
                c["pin"] = info["pin"]
                changed = True
        if changed:
            save_cameras(cams)
        return discovered_list, None
    except Exception as e:
        return [], str(e)


def scan_adb_for_cctv():
    """Optionally reads connected ADB phone's HomeCctvCam notification if user has ADB connected."""
    results = []
    try:
        out = subprocess.check_output(["adb", "devices"], stderr=subprocess.STDOUT, text=True, timeout=3)
        serials = []
        for line in out.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                serials.append(parts[0])
        for s in serials:
            try:
                notif = subprocess.check_output(
                    ["adb", "-s", s, "shell", "dumpsys notification --noredact"],
                    stderr=subprocess.STDOUT, text=True, timeout=4
                )
                m = re.search(r"http://[0-9.]+:8080", notif)
                if m:
                    results.append({"serial": s, "url": m.group(0)})
            except Exception:
                pass
    except Exception:
        pass
    return results


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), AdminHandler)
    print(f"Home CCTV Admin running at http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
