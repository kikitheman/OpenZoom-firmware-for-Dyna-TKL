"""Windows raw-HID transport via ctypes (no extra packages). Usage page 0xFF60 / usage 0x61.

hidapi was tried first, but no wheel exists for this Python, so ctypes is used (as tools/winhid.py).
"""
import ctypes as C
import ctypes.wintypes as W
import time
from .via import TransportError, LostError, Reconnects, REPORT, foreign, same_path

VID, PID = 0x5542, 0xC987  # stock ID, still used by the firmware today
IDS = ((0x5542, 0xC987), (0x1209, 0xCA75), (0xFEED, 0x4846))  # also accepts the pid.codes ID (1209:CA75) the project has requested, and our Hall Effect board (zoom_dyna_he)
USAGE_PAGE, USAGE = 0xFF60, 0x61

try:
    setupapi = C.WinDLL("setupapi", use_last_error=True)
    hidd = C.WinDLL("hid", use_last_error=True)
    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = W.HANDLE
    k32.CreateEventW.restype = W.HANDLE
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
            if any(("vid_%04x&pid_%04x" % i) in p.lower() for i in IDS):
                out.append(p)
    setupapi.SetupDiDestroyDeviceInfoList(W.HANDLE(h))
    return out


def _open(path, access):
    h = k32.CreateFileW(path, access, 3, None, 3, 0, None)
    return None if h in (None, W.HANDLE(-1).value) else h


def find_raw_path():
    """Path of the VIA raw-HID interface, or None."""
    return next(iter(find_raw_paths()), None)


def find_raw_paths():
    """Paths of the VIA raw-HID interfaces of every keyboard that is there."""
    if hidd is None:
        return []
    found = []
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
            found.append(p)
    return found


class _OVERLAPPED(C.Structure):
    _fields_ = [("Internal", C.c_size_t), ("InternalHigh", C.c_size_t), ("Offset", W.DWORD),
                ("OffsetHigh", W.DWORD), ("hEvent", W.HANDLE)]


_FILE_FLAG_OVERLAPPED = 0x40000000
_ERROR_IO_PENDING = 997
_WAIT_OBJECT_0 = 0
_ERROR_GEN_FAILURE = 31


class _Read:
    """One overlapped ReadFile: no helper thread, the wait happens on an event with a timeout."""

    def __init__(self, t):
        self.t = t
        self.buf = C.create_string_buffer(REPORT + 1)
        self.ov = _OVERLAPPED()
        self.ov.hEvent = t.ev
        k32.ResetEvent(W.HANDLE(t.ev))
        self.got = W.DWORD()
        self.failed = False
        if not k32.ReadFile(W.HANDLE(t.rh), self.buf, REPORT + 1, None, C.byref(self.ov)):
            self.failed = C.get_last_error() != _ERROR_IO_PENDING

    def result(self, timeout_s):
        """-> bytes, b"" when the read failed (unplugged), or None on timeout (the read is cancelled)."""
        if self.failed:
            return b""
        h = W.HANDLE(self.t.rh)
        if k32.WaitForSingleObject(W.HANDLE(self.t.ev), int(timeout_s * 1000)) != _WAIT_OBJECT_0:
            k32.CancelIoEx(h, C.byref(self.ov))
            # wait for the cancel to finish: the buffer must stay valid until Windows is done with it
            if k32.GetOverlappedResult(h, C.byref(self.ov), C.byref(self.got), True) and self.got.value:
                return self.buf.raw[:self.got.value]  # arrived just before the cancel
            return None
        if k32.GetOverlappedResult(h, C.byref(self.ov), C.byref(self.got), False) and self.got.value:
            return self.buf.raw[:self.got.value]
        return b""


class _Write:
    """One overlapped WriteFile (Transport.write_many)."""

    def __init__(self):
        self.ev = k32.CreateEventW(None, True, False, None)
        self.buf, self.ov, self.n = C.create_string_buffer(REPORT + 1), _OVERLAPPED(), W.DWORD()

    def start(self, handle, data):
        self.buf.raw = b"\x00" + bytes(data[:REPORT]).ljust(REPORT, b"\0")
        self.ov = _OVERLAPPED()
        self.ov.hEvent = self.ev
        k32.ResetEvent(W.HANDLE(self.ev))
        return bool(k32.WriteFile(W.HANDLE(handle), self.buf, REPORT + 1, None, C.byref(self.ov))) or C.get_last_error() == _ERROR_IO_PENDING

    def done(self, handle, timeout_s):
        """Waits for it; one that takes too long is cancelled. Windows is done with the buffer when this returns."""
        h = W.HANDLE(handle)
        if k32.WaitForSingleObject(W.HANDLE(self.ev), int(timeout_s * 1000)) != _WAIT_OBJECT_0:
            k32.CancelIoEx(h, C.byref(self.ov))
        good = bool(k32.GetOverlappedResult(h, C.byref(self.ov), C.byref(self.n), True))
        self.stuck = not good and C.get_last_error() == _ERROR_GEN_FAILURE
        return good and self.n.value == REPORT + 1


class Transport(Reconnects):
    _mh, _mw = None, ()                                   # write_many: its own handle and its writes, made when first needed
    stuck = False                                         # a write failed on the cable: Windows sends nothing more to the keyboard until it starts anew

    def __init__(self, path, timeout=1.0):
        self.timeout, self._path = timeout, path
        self._xlock = __import__("threading").RLock()     # one request and its answer at a time, whichever thread asks
        self.ev = None
        self._open_handles(path)

    def _open_handles(self, path):
        self.rh = k32.CreateFileW(path, 0x80000000, 3, None, 3, _FILE_FLAG_OVERLAPPED, None)
        if self.rh in (None, W.HANDLE(-1).value):
            self.rh = None
        self.wh = _open(path, 0x40000000)
        self.ev = k32.CreateEventW(None, True, False, None)
        if self.rh is None or self.wh is None or not self.ev:
            self._release()
            raise TransportError("Cannot open the keyboard (another program may be using it).")

    def close(self):
        self._shut = True
        self._release()

    def _find(self):
        return same_path(self._path, find_raw_paths())

    def _open_at(self, path):
        self._open_handles(path)
        self._path, self.stuck = path, False

    def _release(self):
        for h in (getattr(self, "rh", None), getattr(self, "wh", None), getattr(self, "ev", None), self._mh, *(w.ev for w in self._mw)):
            if h:
                k32.CloseHandle(W.HANDLE(h))
        self.rh = self.wh = self.ev = self._mh = None
        self._mw = ()

    def revive(self) -> bool:
        """Has the keyboard start anew over the control channel, which still works when it is stuck, and opens it again. -> False: that did not
        help (a firmware from before v1.1.0, or the cable is out)."""
        out = C.create_string_buffer(b"\0ZDrestart".ljust(REPORT + 1, b"\0"), REPORT + 1)
        h = _open(self._path, 0xC0000000)
        done = h is not None and hidd.HidD_SetOutputReport(W.HANDLE(h), out, REPORT + 1)
        if h is not None:
            k32.CloseHandle(W.HANDLE(h))
        if not done:
            return False
        self._release()
        end = time.monotonic() + 6                        # it goes away about 2 s after the order and is back 1.3 s later: opened before that, the
        mine = self._path
        while mine in find_raw_paths() and time.monotonic() < end:  # connection would be dead a moment later
            time.sleep(0.05)
        time.sleep(0.5)
        for _ in range(30):
            path = same_path(mine, find_raw_paths())
            try:
                if path:
                    self._open_handles(path)
                    self._path, self.stuck = path, False
                    return True
            except TransportError:
                pass
            time.sleep(0.3)
        return False

    def _written(self, good) -> bool:
        self.stuck = not good and C.get_last_error() == _ERROR_GEN_FAILURE
        return bool(good)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def _drain(self, max_reports: int = 16):
        """Discard reports the keyboard sent on its own (screen status, late replies) so the
        next reply we read is really the answer to our request."""
        for _ in range(max_reports):
            if not _Read(self).result(0.015):
                return

    def write(self, data: bytes) -> bool:
        """Send one report without waiting for an answer (oza.UsbLink reads the answers itself)."""
        if self.wh is None:
            return False
        out = b"\x00" + bytes(data[:REPORT]).ljust(REPORT, b"\0")
        n = W.DWORD()
        return self._written(k32.WriteFile(W.HANDLE(self.wh), out, len(out), C.byref(n), None))

    def write_many(self, reports) -> bool:
        """Send several reports in order. All are handed to Windows at once, so that the USB hardware sends one at every turn it has for the
        keyboard: write() waits for each one first and misses turns in between."""
        reports = list(reports)
        if self.wh is None:
            return False
        if self._mh is None and len(reports) > 1:
            self._mh = k32.CreateFileW(self._path, 0x40000000, 3, None, 3, _FILE_FLAG_OVERLAPPED, None)
            if self._mh == W.HANDLE(-1).value:
                self._mh = None
        if self._mh is None:
            return all(self.write(r) for r in reports)
        while len(self._mw) < len(reports):
            self._mw = (*self._mw, _Write())
        ok, started = True, []
        for w, r in zip(self._mw, reports):
            ok = w.start(self._mh, r)
            if not ok:
                break
            started.append(w)
        for w in started:
            ok = w.done(self._mh, 1.0 if ok else 0) and ok           # after a failure the others are only cancelled
            self.stuck = self.stuck or w.stuck
        return ok

    def read(self, timeout_s: float):
        """Next report from the keyboard, None after timeout_s, b"" if the read failed (unplugged)."""
        if self.rh is None:
            return b""
        d = _Read(self).result(timeout_s)
        if not d:
            return d
        return d[1:] if len(d) == REPORT + 1 else d

    def _exchange(self, data: bytes) -> bytes:
        if self.rh is None:
            raise LostError("The keyboard is not open.")
        self._drain()
        rd = _Read(self)  # queued before the write, so the answer cannot be missed
        out = b"\x00" + data
        n = W.DWORD()
        if not self._written(k32.WriteFile(W.HANDLE(self.wh), out, len(out), C.byref(n), None)):
            rd.result(0)
            if self.stuck and self.revive():
                raise TransportError("The connection to the keyboard got stuck and was started again. Please try once more.")
            raise LostError("Write to the keyboard failed (was it unplugged?).")
        end = time.monotonic() + self.timeout
        while True:
            d = rd.result(max(0, end - time.monotonic()))
            if d is None:
                raise TransportError("The keyboard did not answer.")
            if not d:
                raise LostError("Read from the keyboard failed (was it unplugged?).")
            d = d[1:] if len(d) == REPORT + 1 else d
            if not foreign(data, d):
                return d
            rd = _Read(self)                              # Windows keeps what arrives in between
