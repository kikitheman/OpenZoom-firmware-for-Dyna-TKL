# SPDX-License-Identifier: GPL-3.0-or-later
"""Is the cursor in a password field? Windows is asked (UI Automation) for one yes or no about the field with the focus; no text and no
name of anything is read. Best effort: some programs do not say, and then the answer is no. Not tested on every program."""
import os
import threading
import time


def _reader():
    """A function -> bool for the thread that calls this, or None when Windows has no UI Automation."""
    import ctypes
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    class Variant(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("value", ctypes.c_longlong), ("more", ctypes.c_void_p)]

    ole = ctypes.WinDLL("ole32")
    ole.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(Guid)]
    ole.CoCreateInstance.argtypes = [ctypes.POINTER(Guid), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Guid), ctypes.POINTER(ctypes.c_void_p)]
    for f in (ole.CoInitializeEx, ole.CLSIDFromString, ole.CoCreateInstance):
        f.restype = ctypes.c_long
    clear = ctypes.WinDLL("oleaut32").VariantClear
    clear.argtypes = [ctypes.POINTER(Variant)]
    ole.CoInitializeEx(None, 0)
    cls, iid = Guid(), Guid()
    ole.CLSIDFromString("{ff48dba4-60ef-4201-aa87-54103eef594e}", ctypes.byref(cls))       # CUIAutomation
    ole.CLSIDFromString("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}", ctypes.byref(iid))       # IUIAutomation
    uia = ctypes.c_void_p()
    if ole.CoCreateInstance(ctypes.byref(cls), None, 1, ctypes.byref(iid), ctypes.byref(uia)) or not uia:
        return None

    def method(obj, index, *types):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])

    def ask():
        field = ctypes.c_void_p()
        if method(uia, 8, ctypes.POINTER(ctypes.c_void_p))(uia, ctypes.byref(field)) or not field:            # GetFocusedElement
            return False
        try:
            v = Variant()
            if method(field, 10, ctypes.c_int, ctypes.POINTER(Variant))(field, 30019, ctypes.byref(v)):       # GetCurrentPropertyValue, IsPassword
                return False
            yes = v.vt == 11 and bool(v.value & 0xFFFF)                                                       # VT_BOOL
            clear(ctypes.byref(v))
            return yes
        finally:
            method(field, 2)(field)                                                                           # Release
    return ask


class Watch:
    """Asks a few times a second on a thread of its own (a program that hangs can hold the question up). `now` is the last answer."""
    EVERY_S = 0.3

    def __init__(self, reader=None):
        self.now, self._reader, self._stop, self._thread = False, reader or _reader, threading.Event(), None

    def run(self, on):
        if on and self._thread is None and (os.name == "nt" or self._reader is not _reader):
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._loop, args=(self._stop,), daemon=True, name="oz-password-field")
            self._thread.start()
        elif not on and self._thread is not None:
            self._stop.set()
            self._thread, self.now = None, False

    def _loop(self, stop):
        try:
            ask = self._reader()
        except Exception:
            ask = None
        while ask and not stop.is_set():
            try:
                yes = ask()
            except Exception:
                yes = False
            if stop.is_set():
                return
            self.now = yes
            time.sleep(self.EVERY_S)
