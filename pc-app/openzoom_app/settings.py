"""Small per-user settings file (outside the repo)."""
import json
import os
import threading
import time


def path():
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "OpenZoom", "settings.json")


_LOCK = threading.RLock()
TRIES, WAIT_S = 5, 0.05


def _read(tries):
    """The settings, {} when there are none (or the file is damaged), None when the file is there but cannot be read now: on Windows a virus
    scanner or a backup program may hold it for a moment."""
    with _LOCK:                                 # not while save() moves the new file into place: Windows refuses that for an open file
        for _ in range(tries):
            try:
                with open(path(), encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict):
                    return d
                _keep_damaged()
                return {}
            except FileNotFoundError:
                return {}
            except OSError:
                time.sleep(WAIT_S)
            except Exception:
                _keep_damaged()
                return {}
    return None


def _keep_damaged():
    """A file that cannot be understood is put aside, not written over."""
    try:
        os.replace(path(), os.path.join(os.path.dirname(path()), "settings.damaged.json"))
    except OSError:
        return
    print("OpenZoom: the settings file was damaged; kept as settings.damaged.json", flush=True)


def load() -> dict:
    return _read(2) or {}


def save(d: dict):
    """Written to a temporary file and moved into place, so a reader never sees a half-written file."""
    why = None
    with _LOCK:
        for _ in range(TRIES):
            try:
                os.makedirs(os.path.dirname(path()), exist_ok=True)
                tmp = path() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(d, f)
                os.replace(tmp, path())
                return
            except OSError as e:
                why = e
                time.sleep(WAIT_S)
    _trouble("not saved", why)


def _trouble(text, e=None):
    from . import applog                        # it imports this module
    applog.write("settings", "%s%s" % (text, " (%s)" % type(e).__name__ if e else ""))


def update(**kv):
    """Read-modify-write so independent writers do not clobber each other's keys."""
    with _LOCK:
        d = _read(TRIES)
        if d is None:                           # never write over settings that could not be read
            _trouble("not changed: the file cannot be read now")
            return dict(kv)
        changed = _changes(d, kv)
        d.update(kv)
        save(d)
    if changed:
        from . import applog                    # it imports this module
        applog.write("settings", "changed: " + ", ".join(changed))
    return d


def _changes(old, new):
    """What differs, for the log: the names of the settings, with on / off for switches. No values and no names from inside lists
    (programs, themes, places, files): only the screen theme's own option names are given."""
    out = []
    for k, v in new.items():
        was = old.get(k)
        if was == v:
            continue
        if k == "screen_theme" and isinstance(v, dict) and isinstance(was, dict):
            out += ["screen_theme." + n for n in _changes(was, {n: x for n, x in v.items() if n in was})]
        else:
            out.append("%s=%s" % (k, v) if isinstance(v, bool) else k)
    return out


# ---------------------------------------------------------------- app preferences (Settings tab)
DEFAULTS = {
    "ui_scale": 100,            # percent, 75..200
    "font_size": 13,            # base font, pixels
    "theme": "system",          # dark | light | system
    "style": "flat",            # flat | glass (see-through, over a soft colour picture)
    "accent": "",               # accent colour, #rrggbb; "" = none picked, the app's own
    "ui_font": "",              # the name of an installed font for the app's text; "" = the system's
    "start_last_tab": True,
    "last_tab": 0,
    "remember_window": True,
    "geometry": "",             # "WxH+X+Y"
    "default_gif_speed": 0,     # 0 = not set (use the last used speed)
    "weather_interval_min": 30,
    "weather_auto": False,      # Weather page, Refresh and send by itself
    "weather_units": "C",       # C | F (display only; the keyboard frame is always Celsius)
    "auto_connect": True,
    "auto_save": False,         # save Advanced keys, Macros and SOCD to the keyboard as soon as they are edited
    "time_autosync": True,      # set the screen clock from the PC (Weather tab)
    "time_interval_min": 30,
    "time_via_bluetooth": True,  # when the cable is not connected, set the screen clock over the screen's Bluetooth link
    "sysinfo_enabled": True,    # System monitor: send CPU/GPU temperature, fan and network speed to the screen
    "sysinfo_interval_s": 3,
    "animations": True,         # smooth motion: menu pill, tab glide, button-to-progress, hold-to-confirm, loading shimmer
    "close_to_tray": True,      # closing the window hides it to the tray (Windows); Quit is in the tray menu
    "screen_brightness": 100,   # percent, 5..100: backlight of the keyboard screen (sent when the app starts or connects)
    "screen_bluetooth": True,     # without the cable, live data, spectrum and themes go to the screen over Bluetooth (needs pairing)
    "screen_update_check": True,  # look on GitHub (at most once a day) whether a newer screen firmware exists; only a notice, nothing is installed
    "beta_releases": False,     # updates and themes: also take releases marked as pre-release on GitHub
    "start_with_windows": False,  # mirrors the HKCU Run entry (the registry is the truth)
}
_RANGES = {"ui_scale": (75, 200), "font_size": (9, 24), "default_gif_speed": (0, 99), "weather_interval_min": (5, 720), "time_interval_min": (5, 720), "sysinfo_interval_s": (1, 600), "screen_brightness": (5, 100)}


def sanitize(key, value):
    """Coerce a stored/entered value to something valid for `key`; invalid values fall back to the default."""
    d = DEFAULTS[key]
    if isinstance(d, bool):
        return value if isinstance(value, bool) else d
    if isinstance(d, int):
        try:
            v = int(float(value))
        except (TypeError, ValueError):
            return d
        lo, hi = _RANGES.get(key, (0, 10 ** 6))
        return max(lo, min(hi, v))
    if key == "theme":
        return value if value in ("dark", "light", "system") else d
    if key == "style":
        return value if value in ("flat", "glass") else d
    if key == "accent":
        import re
        return value.lower() if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else d
    if key == "ui_font":
        return value.strip()[:80] if isinstance(value, str) else d
    if key == "weather_units":
        return value if value in ("C", "F") else d
    if key == "geometry":
        return value if isinstance(value, str) and parse_geometry(value) else d
    return d


def get(key):
    return sanitize(key, load().get(key, DEFAULTS[key]))


def parse_geometry(s):
    """'WxH+X+Y' -> (w, h, x, y) or None. Tk may write negative positions as '+-8' or '-8'."""
    import re
    m = re.fullmatch(r"(\d+)x(\d+)([+-])(-?\d+)([+-])(-?\d+)", s or "")
    if not m:
        return None
    w, h, sx, x, sy, y = m.groups()
    x, y = int(x), int(y)
    return int(w), int(h), (-abs(x) if sx == "-" else x), (-abs(y) if sy == "-" else y)


def fit_geometry(geo, screen_w, screen_h, min_w=860, min_h=560):
    """Clamp a saved window rectangle so it is fully usable on the current screen. -> 'WxH+X+Y' or None."""
    p = parse_geometry(geo)
    if not p:
        return None
    w, h, x, y = p
    w, h = max(min_w, min(w, screen_w)), max(min_h, min(h, screen_h))
    x = max(0, min(x, screen_w - w))
    y = max(0, min(y, screen_h - h))
    return "%dx%d+%d+%d" % (w, h, x, y)


def reset_prefs():
    with _LOCK:
        d = _read(TRIES)
        if d is None:
            return _trouble("not reset: the file cannot be read now")
        for k in DEFAULTS:
            d.pop(k, None)
        save(d)


def c_to_f(c):
    return c * 9.0 / 5.0 + 32.0


def fmt_temp(c, units):
    return "%.1f %s" % ((c_to_f(c), "F") if units == "F" else (c, "C"))
