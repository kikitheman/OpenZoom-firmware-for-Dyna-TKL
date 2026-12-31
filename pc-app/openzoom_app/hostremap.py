"""Key replacements done on the PC, for when the keyboard is not on the USB cable (Bluetooth or 2.4 GHz).

Over the air the keyboard has no data channel to the app (its wireless HID only carries keys), so the replacement cannot be
handed to the keyboard. Instead the app watches the keys Windows receives with a low-level keyboard hook and, for the keys of
the active program's profile, swallows the key and types the replacement. Windows only. Differences from the keyboard version
(appprofiles.py over USB, zd_appmap.c):
- it sees every keyboard attached to the PC, not just the Zoom (the hook cannot tell them apart);
- it works at the Windows key level, so programs that read the keyboard in a special way (some games, anti-cheat) may ignore the
  typed replacement or the swallowed key;
- it only runs while a profile for the program in front has rules, and stops otherwise."""
import ctypes
import os
import threading
from ctypes import wintypes

from . import extras as X
from . import keycodes as K

MAGIC = 0x4F5A4D50  # dwExtraInfo of the events we type, so the hook never handles its own output

_VK = {}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    _VK["KC_" + _c] = 0x41 + _i
for _i, _c in enumerate("1234567890"):
    _VK["KC_" + _c] = ord(_c)
for _i in range(1, 13):
    _VK["KC_F%d" % _i] = 0x70 + _i - 1
for _i in range(13, 25):
    _VK["KC_F%d" % _i] = 0x7C + _i - 13
_VK.update({
    "KC_ENT": 0x0D, "KC_ESC": 0x1B, "KC_BSPC": 0x08, "KC_TAB": 0x09, "KC_SPC": 0x20, "KC_MINS": 0xBD, "KC_EQL": 0xBB,
    "KC_LBRC": 0xDB, "KC_RBRC": 0xDD, "KC_BSLS": 0xDC, "KC_NUHS": 0xDC, "KC_SCLN": 0xBA, "KC_QUOT": 0xDE, "KC_GRV": 0xC0,
    "KC_COMM": 0xBC, "KC_DOT": 0xBE, "KC_SLSH": 0xBF, "KC_NUBS": 0xE2, "KC_CAPS": 0x14, "KC_PSCR": 0x2C, "KC_SCRL": 0x91,
    "KC_PAUS": 0x13, "KC_INS": 0x2D, "KC_HOME": 0x24, "KC_PGUP": 0x21, "KC_DEL": 0x2E, "KC_END": 0x23, "KC_PGDN": 0x22,
    "KC_RGHT": 0x27, "KC_LEFT": 0x25, "KC_DOWN": 0x28, "KC_UP": 0x26, "KC_NUM": 0x90, "KC_APP": 0x5D,
    "KC_LCTL": 0xA2, "KC_LSFT": 0xA0, "KC_LALT": 0xA4, "KC_LGUI": 0x5B, "KC_RCTL": 0xA3, "KC_RSFT": 0xA1, "KC_RALT": 0xA5,
    "KC_RGUI": 0x5C, "KC_MUTE": 0xAD, "KC_VOLD": 0xAE, "KC_VOLU": 0xAF, "KC_MNXT": 0xB0, "KC_MPRV": 0xB1, "KC_MSTP": 0xB2,
    "KC_MPLY": 0xB3,
})
EXTENDED = {0x2D, 0x24, 0x21, 0x2E, 0x23, 0x22, 0x27, 0x25, 0x26, 0x28, 0x5B, 0x5C, 0xA3, 0xA5, 0x90, 0x2C, 0x5D}
_BY_CODE = {v: n for n, v in K.BASIC.items()}


def vk_of(hid):
    """Windows virtual key of a QMK basic key, or None when the app cannot type it."""
    return _VK.get(_BY_CODE.get(hid, ""))


def mod_vks(mask_code):
    """Virtual keys of the modifiers inside a QMK keycode (0x0100 Ctrl, 0x0200 Shift, 0x0400 Alt, 0x0800 GUI; 0x1000 = right)."""
    mods, right = (mask_code >> 8) & 0x0F, bool(mask_code & 0x1000)
    pairs = [(0x01, 0xA3 if right else 0xA2), (0x02, 0xA1 if right else 0xA0), (0x04, 0xA5 if right else 0xA4),
             (0x08, 0x5C if right else 0x5B)]
    return [vk for bit, vk in pairs if mods & bit]


def host_rules(profile):
    """{source vk: (mod vks, key vk)} for a profile, plus a list of problems. Rules the PC cannot do are skipped."""
    rules, errors = {}, []
    for rule in profile["rules"]:
        if not rule["src"].strip() and not rule["dst"].strip():
            continue
        try:
            src = X.parse_basic(rule["src"])
            dst = X.parse_code(rule["dst"])
        except X.ExtrasError as e:
            errors.append(str(e))
            continue
        if not src or not dst or dst >= 0x2000:
            errors.append("Cannot do this rule on the PC: %s becomes %s" % (rule["src"], rule["dst"]))
            continue
        svk, dvk = vk_of(src), vk_of(dst & 0xFF)
        if svk is None or dvk is None:
            errors.append("The PC cannot type %s or %s" % (rule["src"], rule["dst"]))
            continue
        rules[svk] = (mod_vks(dst), dvk)
    return rules, errors


class Translator:
    """The decision logic of the hook, apart from Windows: key events in, keys to type out."""

    def __init__(self, send):
        self.send = send  # send(vk, down: bool)
        self.rules = {}
        self.held = {}  # source vk -> (mod vks, key vk) pressed
        self.owed = []  # releases Windows did not take (locked screen): tried again

    def set_rules(self, rules):
        self.rules = dict(rules)

    def _up(self, vk):
        if self.send(vk, False) is False and vk not in self.owed:
            self.owed.append(vk)

    def settle(self):
        owed, self.owed = self.owed, []
        for vk in owed:
            self._up(vk)

    def event(self, vk, down):
        """True when the event was handled here (swallow it)."""
        if down:
            if vk in self.held:  # auto repeat of a replaced key
                self.send(self.held[vk][1], True)
                return True
            if vk not in self.rules:
                return False
            mods, key = self.rules[vk]
            self.held[vk] = (mods, key)
            for m in mods:
                self.send(m, True)
            self.send(key, True)
            return True
        if vk in self.held:
            mods, key = self.held.pop(vk)
            for k in (key, *reversed(mods)):
                self._up(k)
            return True
        return False


if os.name == "nt":
    ULONG_PTR = ctypes.c_size_t

    class _KBD(ctypes.Structure):
        _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ULONG_PTR)]

    class _MI(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _IN(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("ki", _KI), ("mi", _MI)]
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    _HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


def type_key(vk, down):
    """Send one key event to Windows, marked as ours."""
    u = ctypes.windll.user32
    scan = u.MapVirtualKeyW(vk, 0)
    flags = (0 if down else 0x0002) | (0x0001 if vk in EXTENDED else 0)
    i = _IN(type=1)
    i.ki = _KI(vk, scan, flags, 0, MAGIC)
    return u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_IN)) == 1


class HostRemap:
    """Runs the hook on its own thread while there are rules; set_rules({}) removes the hook."""

    def __init__(self, send=None):
        self.tr = Translator(send or type_key)
        self._thread = None
        self._tid = 0
        self._ready = threading.Event()
        self.active = False

    def set_rules(self, rules):
        self.tr.set_rules(rules)
        self.tr.settle()
        if rules and not self.active and os.name == "nt":
            self._start()
        elif not rules and self.active:
            self._stop()

    def _start(self):
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(2)

    def _run(self):
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        u.SetWindowsHookExW.restype = wintypes.HHOOK
        u.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        k.GetModuleHandleW.restype = wintypes.HMODULE
        k.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        u.CallNextHookEx.restype = ctypes.c_ssize_t
        u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]

        def proc(n, wp, lp):
            try:
                if n >= 0:
                    s = ctypes.cast(lp, ctypes.POINTER(_KBD)).contents
                    if s.dwExtraInfo != MAGIC and self.tr.event(s.vkCode, wp in (0x100, 0x104)):
                        return 1
            except Exception:
                pass
            return u.CallNextHookEx(None, n, wp, lp)

        self._proc = _HOOKPROC(proc)  # keep a reference
        hook = u.SetWindowsHookExW(13, self._proc, k.GetModuleHandleW(None), 0)
        self._tid = k.GetCurrentThreadId()
        self.active = bool(hook)
        self.error = 0 if hook else ctypes.get_last_error() or k.GetLastError()
        self._ready.set()
        if not hook:
            return
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        u.UnhookWindowsHookEx(hook)
        self.active = False

    def _stop(self):
        if self._tid:
            ctypes.windll.user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)  # WM_QUIT
        if self._thread is not None:
            self._thread.join(2)
        self.active = False
        # let go of anything still held so no key stays down
        for vk, (mods, key) in list(self.tr.held.items()):
            self.tr.event(vk, False)
