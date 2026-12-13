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
                return os.path.basename(buf.value).lower()
        finally:
            k.CloseHandle(h)
    except Exception:
        pass
    return ""


def load():
    d = settings.load().get("app_profiles")
    if not isinstance(d, dict):
        return {"enabled": False, "profiles": []}
    profs = []
    for p in d.get("profiles", []):
        if isinstance(p, dict) and str(p.get("exe", "")).strip():
            rules = [{"src": str(r.get("src", "")), "dst": str(r.get("dst", ""))}
                     for r in p.get("rules", []) if isinstance(r, dict)]
            profs.append({"name": str(p.get("name", "")) or str(p["exe"]), "exe": str(p["exe"]).strip().lower(), "rules": rules})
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
        self.applied = None  # (exe or None, signature) last sent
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

    def reload(self):
        self.cfg = load()
        self.applied = None

    def reset(self):
        """Forget what the keyboard has (it was unplugged or reset)."""
        self.applied = None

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
        entries, self.errors = profile_entries(prof, keymap[0]) if prof else ([], [])
        sig = (prof["exe"] if prof else None, tuple(entries))
        if sig == self.applied:
            return False
        if prof is None and self.applied is None:
            self.applied = sig  # nothing was sent yet and nothing to send: leave the keyboard alone
            return False
        try:
            via.appmap_set(entries)
        except Exception:
            self.applied = None
            return False
        self.applied = sig
        return True
