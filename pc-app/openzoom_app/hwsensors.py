"""Full hardware sensors (CPU temperature, fan speeds) through the OpenZoom sensor helper.

The helper (sensors_helper/OpenZoomSensors.cs) uses LibreHardwareMonitorLib, which needs administrator rights
for CPU sensors. It is installed once (one UAC prompt) into Program Files and started from a scheduled task, so
the app itself never runs elevated. It answers over UDP on 127.0.0.1 only and exits by itself when nobody asks.

Without administrator rights (e.g. a managed work PC) everything else keeps working; only CPU temperature and
fan speeds are missing, and the app says so.
"""
import json
import os
import socket
import subprocess
import sys
import time

PORT = 47613
TASK = "OpenZoom Sensors"
EXE = "OpenZoomSensors.exe"
NO_ADMIN = ("Administrator rights are not available on this PC (for example a managed work computer), or the "
            "prompt was declined. Everything else keeps working; CPU temperature and fan speed will not be shown.")
_NO_WINDOW = 0x08000000


def bundled_dir():
    """Folder with the helper and its libraries inside this app (PyInstaller bundle or source checkout)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "sensors_helper")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sensors_helper", "bin")


def installed_exe():
    return os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "OpenZoom", "Sensors", EXE)


def is_installed():
    return sys.platform == "win32" and os.path.isfile(installed_exe())


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def is_outdated():
    """True when the installed helper differs from the one in this app (e.g. an older build that still opened a
    console window). It is then not started; Settings offers 'Update' (one Windows prompt)."""
    if not is_installed():
        return False
    # helper.ver names the sources the helper was built from: every release builds the exe anew, and only a changed one
    # is worth a Windows prompt
    ver = _read(os.path.join(bundled_dir(), "helper.ver"))
    if ver is not None:
        return _read(os.path.join(os.path.dirname(installed_exe()), "helper.ver")) != ver
    mine = _read(os.path.join(bundled_dir(), EXE))
    return mine is not None and _read(installed_exe()) != mine


def is_ready():
    return is_installed() and not is_outdated()


def _clean(d):
    """The helper's answer with anything of the wrong kind taken out. Any program on this PC can take the port first
    and answer in its place, so nothing in it is trusted."""
    if not isinstance(d, dict) or d.get("v") != 1:
        return None

    def number(v):
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e5 else None

    out = {"v": 1, "admin": d.get("admin") is True, "err": str(d.get("err") or "")[:200]}
    out.update({k: number(d.get(k)) for k in ("cpu", "gpu", "fan", "gpufan")})
    fans = d.get("fans")
    out["fans"] = [[str(f[0])[:40], number(f[1])] for f in (fans if isinstance(fans, list) else [])[:16]
                   if isinstance(f, list) and len(f) == 2 and number(f[1]) is not None]
    return out


class HelperClient:
    """Asks the helper for one reading. Starts it (scheduled task) when it does not answer, at most once a minute."""

    def __init__(self, port=PORT, start=None, installed=None):
        self.port = port
        self._sock = None
        self._last_start = 0.0
        self._start = start or self._start_task
        self._installed = installed or self._ready_cached
        self._ready, self._ready_t = False, -1e9

    def _ready_cached(self):
        """is_ready() re-checked at most once a minute (it reads two small files)."""
        if time.monotonic() - self._ready_t > 60:
            self._ready, self._ready_t = is_ready(), time.monotonic()
        return self._ready

    def _socket(self):
        if self._sock is None:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("127.0.0.1", 0))
            self._sock = s
        return self._sock

    def query(self, timeout=0.5):
        """-> dict from the helper, or None when it is not installed or not answering."""
        if not self._installed():
            return None
        s = self._socket()
        try:
            while True:  # drop late answers to earlier questions
                s.setblocking(False)
                s.recv(4096)
        except OSError:
            pass
        s.settimeout(timeout)
        try:
            s.sendto(b"?", ("127.0.0.1", self.port))
            data, addr = s.recvfrom(8192)
        except OSError:
            data = None
        if not data:
            if time.monotonic() - self._last_start > 60:
                self._last_start = time.monotonic()
                self._start()
            return None
        try:
            d = json.loads(data.decode("utf-8"))
        except ValueError:
            return None
        return _clean(d)

    @staticmethod
    def _start_task():
        try:
            subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "schtasks.exe"), "/Run", "/TN", TASK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=_NO_WINDOW)
        except OSError:
            pass

    def close(self):
        if self._sock is not None:
            self._sock.close()
            self._sock = None


def _run_elevated(exe, args, timeout_s=120):
    """Run exe elevated (UAC prompt) and wait. -> (ok, message)."""
    import ctypes as C
    from ctypes import wintypes as W

    class SEI(C.Structure):
        _fields_ = [("cbSize", W.DWORD), ("fMask", C.c_ulong), ("hwnd", W.HWND), ("lpVerb", W.LPCWSTR),
                    ("lpFile", W.LPCWSTR), ("lpParameters", W.LPCWSTR), ("lpDirectory", W.LPCWSTR), ("nShow", C.c_int),
                    ("hInstApp", W.HINSTANCE), ("lpIDList", C.c_void_p), ("lpClass", W.LPCWSTR), ("hkeyClass", W.HKEY),
                    ("dwHotKey", W.DWORD), ("hIcon", W.HANDLE), ("hProcess", W.HANDLE)]

    sei = SEI()
    sei.cbSize = C.sizeof(sei)
    sei.fMask = 0x40 | 0x400  # SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI
    sei.lpVerb, sei.lpFile, sei.lpParameters = "runas", exe, args
    sei.lpDirectory = os.path.dirname(exe)
    sei.nShow = 0
    sh = C.WinDLL("shell32", use_last_error=True)
    k32 = C.WinDLL("kernel32", use_last_error=True)
    if not sh.ShellExecuteExW(C.byref(sei)):
        err = C.get_last_error()
        if err == 1223:  # ERROR_CANCELLED: prompt declined, or no administrator account available
            return False, NO_ADMIN
        return False, "Could not start the sensor helper (Windows error %d). %s" % (err, NO_ADMIN)
    if not sei.hProcess:
        return False, "The sensor helper did not start."
    k32.WaitForSingleObject(sei.hProcess, int(timeout_s * 1000))
    code = W.DWORD()
    k32.GetExitCodeProcess(sei.hProcess, C.byref(code))
    k32.CloseHandle(sei.hProcess)
    if code.value == 0:
        return True, ""
    if code.value == 2:
        return False, NO_ADMIN
    if code.value == 4:
        return False, ("The Windows account you are signed in with is not an administrator, so the sensor helper cannot be set up for it. "
                       "CPU temperature and fan speed will not be shown.")
    return False, "Setting up the sensor helper failed (exit code %d)." % code.value


def install():
    """One UAC prompt: copies the helper to Program Files and registers the scheduled task. -> (ok, message)."""
    if sys.platform != "win32":
        return False, "Full sensors are Windows only. On Linux the app reads the kernel sensors directly."
    exe = os.path.join(bundled_dir(), EXE)
    if not os.path.isfile(exe):
        return False, "The sensor helper is missing from this build (%s)." % exe
    ok, msg = _run_elevated(exe, "--install")
    if ok:
        HelperClient._start_task()
    return ok, msg


def uninstall():
    if not is_installed():
        return True, ""
    exe = os.path.join(bundled_dir(), EXE)  # not the installed copy: it removes its own folder
    return _run_elevated(exe, "--uninstall")
