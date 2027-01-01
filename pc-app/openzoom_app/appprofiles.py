"""Per-program key replacements: which program is in front, which profile that means, and what the keyboard gets.

A profile is a program name (e.g. photoshop.exe) and rules "this base-layer key sends that instead". The keyboard keeps
the replacements in RAM only (zd_appmap.c), so nothing is written to its memory when you switch windows, and it starts
normal after a reset. Profiles are stored in the app's settings file."""
import os
import sys

from . import extras as X
from . import settings

MAX_RULES = 24
DEFAULT = {"enabled": False, "profiles": []}


def foreground_exe():
    """File name (lower case) of the program that owns the window in front, or '' if unknown. Windows only."""
    return os.path.basename(foreground_path())


def foreground_path():
    """Its whole path, lower case, or ''."""
    if os.name != "nt":
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        u.GetForegroundWindow.restype = wintypes.HWND
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        k.OpenProcess.restype = wintypes.HANDLE
        h = k.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                return buf.value.lower()
        finally:
            k.CloseHandle(h)
    except Exception:
        pass
    return ""


LIGHT_DEFAULT = {"on": False, "effect": 1, "hue": 0, "sat": 255, "brightness": 255}


def clean_light(d):
    """A profile's lighting: on, the effect id (V.EFFECTS), hue, saturation and brightness 0..255. Anything else falls back to the default."""
    from . import via as V
    out = dict(LIGHT_DEFAULT)
    out["on"] = bool(d.get("on"))
    for k in ("hue", "sat", "brightness"):
        try:
            out[k] = max(0, min(255, int(d.get(k, out[k]))))
        except (TypeError, ValueError):
            pass
    try:
        e = int(d.get("effect", out["effect"]))
        out["effect"] = e if e in dict(V.EFFECTS) else out["effect"]
    except (TypeError, ValueError):
        pass
    return out


def _good_light(d):
    keys = ("effect", "hue", "sat", "brightness")
    return d if isinstance(d, dict) and all(isinstance(d.get(k), int) and 0 <= d[k] <= 255 for k in keys) else None


def load():
    d = settings.load().get("app_profiles")
    if not isinstance(d, dict):
        return {"enabled": False, "profiles": []}
    profs = []
    for p in d.get("profiles", []):
        if isinstance(p, dict) and str(p.get("exe", "")).strip():
            rules = [{"src": str(r.get("src", "")), "dst": str(r.get("dst", ""))}
                     for r in p.get("rules", []) if isinstance(r, dict)]
            prof = {"name": str(p.get("name", "")) or str(p["exe"]), "exe": str(p["exe"]).strip().lower(), "rules": rules}
            if isinstance(p.get("light"), dict):
                prof["light"] = clean_light(p["light"])
            profs.append(prof)
    return {"enabled": bool(d.get("enabled")), "wireless": d.get("wireless", True) is not False, "profiles": profs}


def save(cfg):
    settings.update(app_profiles=cfg)


def find_profile(cfg, exe):
    exe = (exe or "").lower()
    for p in cfg["profiles"]:
        if p["exe"] == exe:
            return p
    return None


def rule_entries(rule, base):
    """[(row, col, keycode)] for one rule. `base` is the layer 0 keymap [row][col] -> keycode. Raises X.ExtrasError."""
    src = X.parse_basic(rule["src"])
    if not src:
        raise X.ExtrasError("Choose the key to replace")
    dst = X.parse_code(rule["dst"])
    if dst == 0:
        raise X.ExtrasError("Choose what the key should send")
    if dst >= 0x2000:
        raise X.ExtrasError("Only keys and modifier combinations (like Ctrl+Z) can be sent, not %s" % rule["dst"])
    out = [(r, c, dst) for r, row in enumerate(base) for c, kc in enumerate(row) if kc == src]
    if not out:
        raise X.ExtrasError("%s is not on the base layer of the keyboard" % rule["src"])
    return out


def profile_entries(profile, base):
    """(entries, errors) for a profile; bad rules are skipped and reported."""
    entries, errors = [], []
    for rule in profile["rules"]:
        if not rule["src"].strip() and not rule["dst"].strip():
            continue
        try:
            entries += rule_entries(rule, base)
        except X.ExtrasError as e:
            errors.append(str(e))
    if len(entries) > MAX_RULES:
        errors.append("More than %d replaced keys; the rest are ignored" % MAX_RULES)
        entries = entries[:MAX_RULES]
    return entries, errors


class Engine:
    """Polls the program in front and keeps the keyboard in step. `get_state()` -> (via, base keymap) or (None, None)."""

    def __init__(self, get_state, foreground=foreground_exe, host=None):
        self.get_state = get_state
        self.host = host  # HostRemap: does the same on the PC when the keyboard is not on the USB cable
        self.host_errors = []
        self.foreground = foreground
        self.applied = None  # (exe or None, signature) last sent, None = the keyboard may hold anything
        self._clear_tries = 0
        # the keyboard's own lighting, kept while a program's lighting is on; also on disk, for an app that was ended in between
        self.light_saved = _good_light(settings.load().get("app_light_saved"))
        self.light_applied = None  # what the lighting was last set to (None = the keyboard's own, or unknown)
        self._lent_stale = False   # the keyboard's copy of light_saved is behind
        self.current = ""
        self.cfg = load()
        self.errors = []

    def _tick_host(self, exe):
        """Over Bluetooth / 2.4 GHz (no USB connection to the keyboard): the PC does the replacing."""
        if self.host is None:
            return
        prof = find_profile(self.cfg, exe) if (exe and self.cfg["enabled"] and self.cfg.get("wireless", True)) else None
        if prof is None:
            self.host_errors = []
            self.host.set_rules({})
            return
        from . import hostremap
        rules, self.host_errors = hostremap.host_rules(prof)
        self.current = exe
        self.host.set_rules(rules)

    def sync_light(self, via, desired):
        """Put the program's lighting on the keyboard (not saved to its memory) and the keyboard's own back when the program leaves.
        desired: a clean_light dict with on=True, or None."""
        key = tuple(sorted(desired.items())) if desired else None
        try:
            self.check_light_keys(via)
        except Exception:
            return
        if key == self.light_applied and (desired or self.light_saved is None):
            return
        try:
            if desired:
                if self.light_saved is None:
                    self.light_saved = via.rgb_get()
                    settings.update(app_light_saved=self.light_saved)
                via.light_lend(self.light_saved)        # first: a lighting key must find the user's own from the start
                self._lent_stale = False
                via.rgb_set("effect", desired["effect"])
                via.rgb_set("color", desired["hue"], desired["sat"])
                via.rgb_set("brightness", desired["brightness"])
            elif self.light_saved is not None:
                s = self.light_saved
                via.rgb_set("effect", s["effect"])
                via.rgb_set("color", s["hue"], s["sat"])
                via.rgb_set("brightness", s["brightness"])
                via.light_lend(None)
                self.light_saved = None
                settings.update(app_light_saved=None)
            self.light_applied = key
        except Exception:
            self.light_applied = None        # try again at the next poll

    def check_light_keys(self, via):
        """A lighting key pressed on the keyboard ended the program's lighting there: what it shows now is the user's own."""
        if self.light_saved is None:
            return
        lent = via.light_lent()
        if lent is False:
            self.light_saved = None                  # light_applied stays: not lit again before the program changes
            settings.update(app_light_saved=None)
        elif lent and self._lent_stale:
            via.light_lend(self.light_saved)
            self._lent_stale = False

    def own_light_changed(self, key, value):
        """The user set their own lighting while a program's is on: that is what comes back afterwards."""
        if self.light_saved is not None:
            self.light_saved = dict(self.light_saved, **{key: value})
            self._lent_stale = True                  # the keyboard gets the new values at the next look
            settings.update(app_light_saved=self.light_saved)

    def reload(self):
        self.cfg = load()
        self.applied = None

    def reset(self):
        """Forget what the keyboard has (it was unplugged or reset)."""
        self.applied = self.light_applied = None
        self._clear_tries = 0

    def tick(self):
        """One poll. Returns True when something was sent to the keyboard."""
        via, keymap = self.get_state()
        exe = self.foreground() if self.cfg["enabled"] else ""
        if via is None or not keymap:
            self.applied = None
            self._tick_host(exe)
            return False
        self._tick_host("")  # on the USB cable the keyboard itself does it
        if self.cfg["enabled"] and not exe:
            return False  # nothing readable in front (secure desktop, lock screen): keep what is set
        self.current = exe
        prof = find_profile(self.cfg, exe) if self.cfg["enabled"] else None
        self.sync_light(via, prof["light"] if prof and prof.get("light", {}).get("on") else None)
        entries, self.errors = profile_entries(prof, keymap[0]) if prof else ([], [])
        sig = (prof["exe"] if prof else None, tuple(entries))
        if sig == self.applied:
            return False
        try:
            via.appmap_set(entries)   # also an empty table after connecting: an app that was ended may have left one behind
        except Exception:
            self._clear_tries += 1
            # firmware without replacements refuses the empty table every time: stop asking
            self.applied = sig if not entries and self._clear_tries >= 5 else None
            return False
        self._clear_tries = 0
        changed = prof is not None or self.applied is not None
        self.applied = sig
        return changed
