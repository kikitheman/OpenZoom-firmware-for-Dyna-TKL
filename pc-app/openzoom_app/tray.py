"""Windows notification-area (tray) icon, single-instance lock and start-with-Windows, with plain ctypes only.

The icon lives on its own thread with its own hidden message window; menu clicks are handed to the Tk thread
through the callbacks (App.after). Nothing here runs unless the tray is started, and it idles in GetMessage.
"""
import ctypes as C
import os
import sys
import threading
from ctypes import wintypes as W

WIN = sys.platform == "win32"
WM_USER = 0x0400
WM_TRAY = WM_USER + 1
WM_SHOW = WM_USER + 2
WM_TIP = WM_USER + 3
APP_TITLE = "OpenZoomTKL Toolbox"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "OpenZoom"
MUTEX = "Local\\OpenZoomApp"


def asset(name):
    """File in openzoom_app/assets (also inside the PyInstaller bundle: data is added at the same relative path)."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", name)


# ------------------------------------------------------------------ single instance
_mutex = None


def acquire_single_instance():
    """True when this is the only OpenZoomTKL Toolbox; False when another copy runs (it is then brought to the front)."""
    global _mutex
    if not WIN:
        return True
    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = W.HANDLE
    _mutex = k32.CreateMutexW(None, False, MUTEX)
    if C.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        show_existing()
        return False
    return True


def release_single_instance():
    global _mutex
    if _mutex:
        C.WinDLL("kernel32").CloseHandle(W.HANDLE(_mutex))
        _mutex = None


def show_existing():
    """Ask the running copy to show its window (through its tray window; works while hidden)."""
    u = C.WinDLL("user32")
    u.FindWindowW.restype = W.HWND
    h = u.FindWindowW("OpenZoomTrayWindow", None)
    if h:
        u.PostMessageW(W.HWND(h), WM_SHOW, 0, 0)


# ------------------------------------------------------------------ start with Windows
def startup_command(minimized=True):
    if getattr(sys, "frozen", False):
        cmd = '"%s"' % sys.executable
    else:
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            exe = exe[:-10] + "pythonw.exe"
        script = os.path.abspath(sys.argv[0])
        cmd = '"%s" "%s"' % (exe, script)
    return cmd + (" --minimized" if minimized else "")


def startup_enabled():
    if not WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_startup(on):
    """Per-user (no administrator rights): HKCU Run key."""
    if not WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ tray icon
WM_CLOSE, WM_DESTROY, WM_COMMAND = 0x0010, 0x0002, 0x0111
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
ID_OPEN, ID_QUIT = 1, 2
LRESULT = C.c_ssize_t


class _GUID(C.Structure):
    _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", C.c_ubyte * 8)]


class _NID(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                ("uCallbackMessage", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128),
                ("dwState", W.DWORD), ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256),
                ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                ("guid", _GUID), ("hBalloonIcon", W.HICON)]


_WNDPROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)


class _WNDCLASS(C.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", _WNDPROC), ("cbClsExtra", C.c_int), ("cbWndExtra", C.c_int),
                ("hInstance", W.HINSTANCE), ("hIcon", W.HICON), ("hCursor", W.HANDLE), ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


class Tray:
    """Tray icon with a menu (Open / Quit). on_open and on_quit are called on the tray thread: hand over to Tk."""

    def __init__(self, tip, on_open, on_quit, icon_path=None):
        self.tip, self.on_open, self.on_quit = tip, on_open, on_quit
        self.icon_path = icon_path or asset("openzoom.ico")
        self.hwnd = None
        self._ready = threading.Event()
        self._thread = None

    def start(self):
        if not WIN or self._thread:
            return False
        self._thread = threading.Thread(target=self._run, daemon=True, name="tray")
        self._thread.start()
        return self._ready.wait(3) and bool(self.hwnd)

    def stop(self):
        if self.hwnd:
            C.WinDLL("user32").PostMessageW(W.HWND(self.hwnd), WM_CLOSE, 0, 0)

    def set_tip(self, tip):
        """The text shown while the pointer rests on the icon. May be called from any thread."""
        self.tip = tip
        if self.hwnd:
            C.WinDLL("user32").PostMessageW(W.HWND(self.hwnd), WM_TIP, 0, 0)

    # ---- thread body
    def _run(self):
        u, k32, sh = C.WinDLL("user32", use_last_error=True), C.WinDLL("kernel32"), C.WinDLL("shell32")
        u.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.CreateWindowExW.restype = W.HWND
        u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int,
                                      W.HWND, W.HANDLE, W.HINSTANCE, C.c_void_p]
        u.PostQuitMessage.argtypes = [C.c_int]
        u.DestroyWindow.argtypes = [W.HWND]
        u.CreatePopupMenu.restype = W.HANDLE
        u.LoadImageW.restype = W.HANDLE
        k32.GetModuleHandleW.restype = W.HINSTANCE
        hinst = k32.GetModuleHandleW(None)
        taskbar_created = u.RegisterWindowMessageW("TaskbarCreated")
        icon = u.LoadImageW(None, self.icon_path, 1, u.GetSystemMetrics(49), u.GetSystemMetrics(50), 0x10)

        def nid():
            n = _NID()
            n.cbSize = C.sizeof(n)
            n.hWnd, n.uID, n.uFlags = self.hwnd, 1, NIF_MESSAGE | NIF_ICON | NIF_TIP
            n.uCallbackMessage, n.hIcon, n.szTip = WM_TRAY, icon, self.tip[:127]
            return n

        def menu():
            m = u.CreatePopupMenu()
            u.AppendMenuW(W.HANDLE(m), 0, ID_OPEN, "Open OpenZoomTKL Toolbox")
            u.AppendMenuW(W.HANDLE(m), 0x800, 0, None)  # separator
            u.AppendMenuW(W.HANDLE(m), 0, ID_QUIT, "Quit")
            u.SetMenuDefaultItem(W.HANDLE(m), ID_OPEN, 0)
            pt = W.POINT()
            u.GetCursorPos(C.byref(pt))
            u.SetForegroundWindow(self.hwnd)  # required, or the menu does not close when clicking elsewhere
            cmd = u.TrackPopupMenu(W.HANDLE(m), 0x180 | 0x2, pt.x, pt.y, 0, self.hwnd, None)  # RETURNCMD|NONOTIFY|BOTTOMALIGN-ish
            u.DestroyMenu(W.HANDLE(m))
            return cmd

        def proc(hwnd, msg, wp, lp):
            if msg == WM_TRAY:
                if lp in (0x202, 0x203):  # left click / double click
                    self.on_open()
                elif lp == 0x205:  # right click
                    c = menu()
                    if c == ID_OPEN:
                        self.on_open()
                    elif c == ID_QUIT:
                        self.on_quit()
                return 0
            if msg == WM_SHOW:
                self.on_open()
                return 0
            if msg == WM_TIP:
                sh.Shell_NotifyIconW(NIM_MODIFY, C.byref(nid()))
                return 0
            if msg == taskbar_created:  # Explorer restarted: put the icon back
                sh.Shell_NotifyIconW(NIM_ADD, C.byref(nid()))
                return 0
            if msg == WM_CLOSE:
                sh.Shell_NotifyIconW(NIM_DELETE, C.byref(nid()))
                u.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                u.PostQuitMessage(0)
                return 0
            return u.DefWindowProcW(hwnd, msg, wp, lp)

        self._proc = _WNDPROC(proc)  # keep a reference
        wc = _WNDCLASS()
        wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = self._proc, hinst, "OpenZoomTrayWindow"
        u.RegisterClassW(C.byref(wc))
        self.hwnd = u.CreateWindowExW(0, "OpenZoomTrayWindow", "OpenZoom tray", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd or not sh.Shell_NotifyIconW(NIM_ADD, C.byref(nid())):
            self.hwnd = None
            self._ready.set()
            return
        self._ready.set()
        msg = W.MSG()
        while u.GetMessageW(C.byref(msg), None, 0, 0) > 0:
            u.TranslateMessage(C.byref(msg))
            u.DispatchMessageW(C.byref(msg))
