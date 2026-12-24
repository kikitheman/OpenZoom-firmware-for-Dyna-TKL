"""The title bar in the colours of the new window. Windows 11 draws it, so its buttons, snapping and dragging stay as they are; only its colours are ours
and its text and small icon are not seen (the taskbar still has them). Elsewhere, and on a Windows that cannot do it, nothing happens."""
import os

from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QColor, QWindow

DARK, BORDER, CAPTION, TEXT = 20, 34, 35, 36            # DWMWA_USE_IMMERSIVE_DARK_MODE, _BORDER_COLOR, _CAPTION_COLOR, _TEXT_COLOR
WM_SETICON = 0x80


def colorref(c):
    return c.red() | c.green() << 8 | c.blue() << 16


def over(top, below):
    """A colour with transparency laid on a solid one."""
    a = top.alphaF()
    return QColor(*(round(t * a + b * (1 - a)) for t, b in zip(top.getRgb()[:3], below.getRgb()[:3])))


class TitleBar(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.done = None                                # what Windows took last: {attribute: value}; tests read it
        self.empty = None

    @Slot(QObject, QColor, QColor, bool)
    def dress(self, win, back, line, light):
        from PySide6.QtGui import QGuiApplication
        if os.name != "nt" or not isinstance(win, QWindow) or QGuiApplication.platformName() != "windows":
            return
        import ctypes
        import ctypes.wintypes as w
        try:
            hwnd = w.HWND(int(win.winId()))
            user = ctypes.windll.user32
            if self.empty is None:                      # a small icon with nothing in it; the taskbar uses the large one
                user.CreateIcon.restype = w.HICON
                self.empty = user.CreateIcon(None, 16, 16, 1, 1, b"\xff" * 32, b"\x00" * 32)
            user.SendMessageW(hwnd, WM_SETICON, w.WPARAM(0), w.LPARAM(self.empty or 0))
            self.done = {}
            for what, value in ((DARK, int(not light)), (CAPTION, colorref(back)), (TEXT, colorref(back)), (BORDER, colorref(over(line, back)))):
                v = w.DWORD(value)
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, what, ctypes.byref(v), ctypes.sizeof(v)) == 0:
                    self.done[what] = value
        except (OSError, AttributeError):
            pass
