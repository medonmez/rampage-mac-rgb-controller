"""
HTTP server and REST API for the Rampage RGB controller.
Standard library only.
"""
import json
import socket
import time
import logging
import threading
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Dict, Any, List, Optional

from ..driver.protocol import CUSTOM_PROFILES
from ..driver import (
    get_driver, MODES, KEYBOARD_LAYOUT, DEFAULT_PALETTE, COLOR_RANDOM, MAX_LEVEL, resolve_mode,
)

logger = logging.getLogger("RampageRGB.Server")

PROFILES_FILE = Path.home() / ".rampage_rgb_profiles.json"
UI_DIR = Path(__file__).resolve().parent.parent / "ui"

PORT_ATTEMPTS = 10

_GLOBAL_HTTPD: Optional[ThreadingHTTPServer] = None

DEFAULT_PROFILES = [
    {"id": "rainbow_wave", "name": "Rainbow Wave", "mode": "rainbow",
     "brightness": 4, "speed": 2, "color": COLOR_RANDOM, "direction_left": False, "is_default": True},
    {"id": "red_dragon", "name": "Red Dragon", "mode": "static",
     "brightness": 4, "speed": 0, "color": 0, "palette": {"0": "#FF0000"}, "is_default": True},
    {"id": "retro_snake", "name": "Retro Snake", "mode": "snake",
     "brightness": 4, "speed": 3, "color": COLOR_RANDOM, "is_default": True},
    {"id": "calm_breath", "name": "Calm Breath", "mode": "breathing",
     "brightness": 3, "speed": 1, "color": 0, "palette": {"0": "#00B4FF"}, "is_default": True},
]

# English names for built-in profiles that older versions saved in Turkish.
LEGACY_PROFILE_NAMES = {
    **{p["id"]: p["name"] for p in DEFAULT_PROFILES},
    "fps_competitive": "FPS Competitive",
    "night_coding": "Night Coding",
    "clean_office": "Office & Typing (White)",
}


def _with_english_name(profile: Dict[str, Any]) -> Dict[str, Any]:
    if profile.get("is_default") and profile.get("id") in LEGACY_PROFILE_NAMES:
        return {**profile, "name": LEGACY_PROFILE_NAMES[profile["id"]]}
    return profile


def load_profiles() -> List[Dict[str, Any]]:
    if not PROFILES_FILE.exists():
        save_profiles(DEFAULT_PROFILES)
        return list(DEFAULT_PROFILES)
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [_with_english_name(p) for p in data] if isinstance(data, list) else list(DEFAULT_PROFILES)
    except Exception as e:
        logger.error(f"Could not read profiles: {e}")
        return list(DEFAULT_PROFILES)


def save_profiles(profiles: List[Dict[str, Any]]) -> bool:
    try:
        tmp = PROFILES_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(profiles, f, ensure_ascii=False, indent=2)
        tmp.replace(PROFILES_FILE)
        return True
    except Exception as e:
        logger.error(f"Could not save profiles: {e}")
        return False


def _opt_level(body: Dict[str, Any], key: str) -> Optional[int]:
    if body.get(key) is None:
        return None
    v = int(body[key])
    if not 0 <= v <= MAX_LEVEL:
        raise ValueError(f"{key} must be between 0 and {MAX_LEVEL}")
    return v


def _palette_arg(value: Any) -> Optional[Dict[int, str]]:
    if not value:
        return None
    if isinstance(value, list):
        return {i: c for i, c in enumerate(value) if c}
    if isinstance(value, dict):
        return {int(k): v for k, v in value.items() if v}
    raise ValueError("palette must be a list or an object")


NAMED_COLORS = {
    "red": "#FF0000", "kırmızı": "#FF0000", "green": "#00FF00", "yeşil": "#00FF00",
    "blue": "#0000FF", "mavi": "#0000FF", "white": "#FFFFFF", "beyaz": "#FFFFFF",
    "cyan": "#00FFFF", "yellow": "#FFFF00", "sarı": "#FFFF00",
    "magenta": "#FF00FF", "purple": "#A020F0", "mor": "#A020F0", "orange": "#FF8000", "turuncu": "#FF8000",
}


def _color_arg(color: Any, palette: Any):
    """Accept a preset index (0-7), 'random'/'rainbow', a colour name or '#RRGGBB'."""
    palette = _palette_arg(palette)
    if color is None or isinstance(color, bool):
        return None, palette
    if isinstance(color, (int, float)) or str(color).isdigit():
        value = int(color)
        if not 0 <= value <= COLOR_RANDOM:
            raise ValueError("color must be between 0 and 7")
        return value, palette
    text = str(color).strip().lower()
    if text in ("random", "rainbow", "rastgele", "renkli"):
        return COLOR_RANDOM, palette
    hex_value = NAMED_COLORS.get(text, text if text.startswith("#") else None)
    if not hex_value:
        raise ValueError(f"Unknown colour: {color}")
    return 0, {**(palette or {}), 0: hex_value}


def _mode_title(profile: Dict[str, Any]) -> str:
    mode = str(profile.get("mode", "")).lower()
    if mode in ("custom", "custom_preset"):
        return f"Custom key profile {profile.get('profile') or profile.get('custom_preset') or 1}"
    try:
        return MODES[resolve_mode(mode)]["title"]
    except ValueError:
        return mode


def apply_settings(body: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a settings body and send it to the keyboard."""
    if str(body.get("mode", "")).lower() in ("custom", "custom_preset"):
        return get_driver().apply_custom(int(body.get("profile") or body.get("custom_preset") or 1))
    mode_id = resolve_mode(body.get("mode"))
    color, palette = _color_arg(body.get("color"), body.get("palette"))
    direction = body.get("direction_left")
    return get_driver().apply(
        mode_id,
        speed=_opt_level(body, "speed"),
        brightness=_opt_level(body, "brightness"),
        color=color,
        direction_left=None if direction is None else bool(direction),
        palette=palette,
    )


class RampageAPIHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, data: Any, status: int = 200):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_json_body(self) -> Optional[Dict[str, Any]]:
        length = int(self.headers.get("Content-Length", 0) or 0)
        if not length:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _result(self, result: Dict[str, Any]):
        drv = get_driver()
        status = drv.get_status(refresh=False)
        self._send_json({**result, "status": status}, 200 if result.get("success") else 503)

    # ------------------------------------------------------------------
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path

        if path == "/api/device/status":
            self._send_json(get_driver().get_status())
        elif path == "/api/device/modes":
            self._send_json({
                "modes": list(MODES.values()),
                "default_palette": DEFAULT_PALETTE,
                "color_random": COLOR_RANDOM,
                "max_level": MAX_LEVEL,
                "custom_profiles": CUSTOM_PROFILES,
            })
        elif path == "/api/device/layout":
            self._send_json({"rows": KEYBOARD_LAYOUT})
        elif path == "/api/profiles":
            self._send_json([{**p, "mode_title": _mode_title(p)} for p in load_profiles()])
        else:
            super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        body = self._read_json_body()
        if body is None:
            self._send_json({"success": False, "error": "Invalid JSON"}, 400)
            return

        drv = get_driver()
        try:
            if path in ("/api/device/apply", "/api/device/mode"):
                self._result(apply_settings(body))
            elif path == "/api/device/static-color":
                self._result(drv.set_static_color(body.get("color", "#FF0000"), _opt_level(body, "brightness")))
            elif path == "/api/device/off":
                self._result(drv.turn_off())
            elif path == "/api/device/on":
                self._result(drv.turn_on())
            elif path == "/api/device/custom":
                self._result(drv.apply_custom(int(body.get("profile", 1))))
            elif path == "/api/device/reconnect":
                ok = drv.connect()
                self._result({"success": ok, "error": None if ok else drv.error})
            elif path == "/api/profiles":
                self._save_profile(body)
            elif path == "/api/profiles/apply":
                target = next((p for p in load_profiles() if p.get("id") == body.get("id")), None)
                if not target:
                    self._send_json({"success": False, "error": "Profile not found"}, 404)
                else:
                    self._result(apply_settings(target))
            elif path == "/api/server/shutdown":
                self._send_json({"success": True})
                threading.Thread(target=_shutdown_soon, daemon=True).start()
            else:
                self._send_json({"success": False, "error": "Not found"}, 404)
        except ValueError as e:
            self._send_json({"success": False, "error": str(e)}, 400)
        except Exception as e:  # keep the server alive no matter what
            logger.exception("Request failed")
            self._send_json({"success": False, "error": f"Unexpected error: {e}"}, 500)

    def _save_profile(self, body: Dict[str, Any]):
        name = str(body.get("name", "")).strip()
        if not name:
            raise ValueError("Profile name cannot be empty")
        mode_id = resolve_mode(body.get("mode"))
        profile = {
            "id": body.get("id") or f"profile_{int(time.time() * 1000)}",
            "name": name[:40],
            "mode": MODES[mode_id]["name"],
            "brightness": _opt_level(body, "brightness"),
            "speed": _opt_level(body, "speed"),
            "color": body.get("color"),
            "direction_left": bool(body.get("direction_left", False)),
            "palette": body.get("palette"),
            "is_default": False,
        }
        profiles = load_profiles()
        for i, p in enumerate(profiles):
            if p.get("id") == profile["id"]:
                profiles[i] = profile
                break
        else:
            profiles.append(profile)
        save_profiles(profiles)
        self._send_json({"success": True, "profile": profile, "profiles": profiles})

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/profiles":
            self._send_json({"success": False, "error": "Not found"}, 404)
            return
        profile_id = urllib.parse.parse_qs(parsed.query).get("id", [None])[0]
        profiles = load_profiles()
        filtered = [p for p in profiles if p.get("id") != profile_id]
        if len(filtered) == len(profiles):
            self._send_json({"success": False, "error": "Profile not found"}, 404)
            return
        save_profiles(filtered)
        self._send_json({"success": True, "profiles": filtered})

    def log_message(self, format, *args):
        pass


def _shutdown_soon():
    time.sleep(0.2)
    if _GLOBAL_HTTPD:
        _GLOBAL_HTTPD.shutdown()


def _probe_port(host: str, port: int) -> str:
    """Return 'free', 'ours' (this app is already running there) or 'other'."""
    target = "127.0.0.1" if host in ("", "0.0.0.0") else host
    try:
        socket.create_connection((target, port), timeout=1).close()
    except OSError:
        return "free"
    try:
        with urllib.request.urlopen(f"http://{target}:{port}/api/device/modes", timeout=2) as res:
            data = json.loads(res.read().decode("utf-8"))
        return "ours" if isinstance(data, dict) and "custom_profiles" in data else "other"
    except Exception:
        return "other"


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = False):
    global _GLOBAL_HTTPD
    # Another program may own the port (even on a wildcard address, where binding
    # 127.0.0.1 would still succeed), so check who answers before using it.
    for candidate in range(port, min(port + PORT_ATTEMPTS, 65536)):
        owner = _probe_port(host, candidate)
        if owner == "ours":
            url = f"http://{host}:{candidate}"
            print(f"Rampage RGB is already running: {url}")
            if open_browser:
                import webbrowser
                webbrowser.open(url)
            return
        if owner == "free":
            break
        print(f"Port {candidate} is used by another program, trying the next one.")
    else:
        print("No free port found. Choose one with --port.")
        return
    port = candidate

    ThreadingHTTPServer.allow_reuse_address = True
    try:
        httpd = ThreadingHTTPServer((host, port), RampageAPIHandler)
    except OSError as e:
        print(f"Could not start the server on {host}:{port}: {e}")
        return
    _GLOBAL_HTTPD = httpd

    url = f"http://{host}:{port}"
    print(f"🚀 Rampage RGB is running at {url}")
    print("Press Ctrl+C or use the Quit button in the app to stop it.")
    get_driver()  # connect early so the first page load is fast

    if open_browser:
        import webbrowser
        webbrowser.open(url)

    try:
        httpd.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        httpd.server_close()
        get_driver().close()
        print("\nServer stopped. Your lighting settings stay saved on the keyboard.")


if __name__ == "__main__":
    run_server()
