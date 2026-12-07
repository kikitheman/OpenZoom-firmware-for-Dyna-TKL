"""Windows raw-HID transport via ctypes (no extra packages). Usage page 0xFF60 / usage 0x61.

hidapi was tried first, but no wheel exists for this Python, so ctypes is used (as tools/winhid.py).
"""
import ctypes as C
import ctypes.wintypes as W
import threading

from .via import TransportError, REPORT

VID, PID = 0x5542, 0xC987
USAGE_PAGE, USAGE = 0xFF60, 0x61

try:
    setupapi = C.WinDLL("setupapi", use_last_error=True)
    hidd = C.WinDLL("hid", use_last_error=True)
    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = W.HANDLE
    setupapi.SetupDiGetClassDevsW.restype = W.HANDLE
except (OSError, AttributeError):  # not Windows (tests)
    setupapi = hidd = k32 = None


class _GUID(C.Structure):
    _fields_ = [("d1", W.DWORD), ("d2", W.WORD), ("d3", W.WORD), ("d4", C.c_ubyte * 8)]


class _IFACE(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("guid", _GUID), ("flags", W.DWORD), ("res", C.c_void_p)]


class _CAPS(C.Structure):
    _fields_ = [("Usage", W.USHORT), ("UsagePage", W.USHORT), ("InLen", W.USHORT),
                ("OutLen", W.USHORT), ("FeatLen", W.USHORT), ("res", W.USHORT * 17), ("rest", W.USHORT * 10)]


def _paths():
    g = _GUID()
    hidd.HidD_GetHidGuid(C.byref(g))
    h = setupapi.SetupDiGetClassDevsW(C.byref(g), None, None, 0x12)
    out, i = [], 0
    while True:
        d = _IFACE()
        d.cbSize = C.sizeof(d)
        if not setupapi.SetupDiEnumDeviceInterfaces(W.HANDLE(h), None, C.byref(g), i, C.byref(d)):
            break
        i += 1
        need = W.DWORD()
        setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(h), C.byref(d), None, 0, C.byref(need), None)
        buf = C.create_string_buffer(need.value)
        C.cast(buf, C.POINTER(W.DWORD))[0] = 8  # cbSize on x64
        if setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(h), C.byref(d), buf, need, None, None):
            p = C.wstring_at(C.addressof(buf) + 4)
            if ("vid_%04x&pid_%04x" % (VID, PID)) in p.lower():
                out.append(p)
    setupapi.SetupDiDestroyDeviceInfoList(W.HANDLE(h))
    return out


def _open(path, access):
    h = k32.CreateFileW(path, access, 3, None, 3, 0, None)
    return None if h in (None, W.HANDLE(-1).value) else h


def find_raw_path():
    """Path of the VIA raw-HID interface, or None."""
    if hidd is None:
        return None
    for p in _paths():
        h = _open(p, 0)  # query access is enough for caps
        if h is None:
            continue
        pp, caps = C.c_void_p(), _CAPS()
        ok = hidd.HidD_GetPreparsedData(W.HANDLE(h), C.byref(pp))
        if ok:
            hidd.HidP_GetCaps(pp, C.byref(caps))
            hidd.HidD_FreePreparsedData(pp)
        k32.CloseHandle(W.HANDLE(h))
        if ok and caps.UsagePage == USAGE_PAGE and caps.Usage == USAGE:
            return p
    return None


class Transport:
    def __init__(self, path, timeout=1.0):
        self.timeout = timeout
        self.rh = _open(path, 0x80000000)
        self.wh = _open(path, 0x40000000)
        if self.rh is None or self.wh is None:
            self.close()
            raise TransportError("Cannot open the keyboard (another program may be using it).")

    def close(self):
        for h in (getattr(self, "rh", None), getattr(self, "wh", None)):
            if h:
                k32.CloseHandle(W.HANDLE(h))
        self.rh = self.wh = None

    def exchange(self, data: bytes) -> bytes:
        res = {}

        def rd():
            buf = C.create_string_buffer(REPORT + 1)
            got = W.DWORD()
            if k32.ReadFile(W.HANDLE(self.rh), buf, REPORT + 1, C.byref(got), None) and got.value:
                res["d"] = buf.raw[:got.value]

        t = threading.Thread(target=rd, daemon=True)
        t.start()
        out = b"\x00" + data
        n = W.DWORD()
        if not k32.WriteFile(W.HANDLE(self.wh), out, len(out), C.byref(n), None):
            k32.CancelIoEx(W.HANDLE(self.rh), None)
            raise TransportError("Write to the keyboard failed (was it unplugged?).")
        t.join(self.timeout)
        if t.is_alive():
            k32.CancelIoEx(W.HANDLE(self.rh), None)
            t.join(1)
            raise TransportError("The keyboard did not answer.")
        d = res.get("d")
        if not d:
            raise TransportError("Read from the keyboard failed (was it unplugged?).")
        return d[1:] if len(d) == REPORT + 1 else d
