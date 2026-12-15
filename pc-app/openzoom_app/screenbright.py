"""Backlight brightness of the keyboard screen: the saved setting and sending it (screen command 0x77).

The screen forgets the level whenever it restarts (cable unplugged, keyboard reset), so the app sends the saved level
when it starts and again whenever a send fails and later works. Changes go out at once. The keyboard also remembers the
last level it saw and sends it again after the screen wakes, and its brightness keys change it (the app does not see
that; "Read from screen" in the card asks the screen for its level and adopts it).
"""
import threading
import time

from . import oza, settings

PRESETS = (25, 50, 75, 100)
RETRY_S = 15.0
RETRIES = 4


class BrightnessSync:
    def __init__(self, send=None, sleep=time.sleep, read=None):
        self._read = read                     # read() -> percent or None; None = ask the screen over USB
        self._send = send                     # send(frames); None = the keyboard over USB (screenfeed.usb_sender)
        self._sleep = sleep
        self._lock = threading.Lock()
        self.pending = True                   # the screen has not been given the saved level yet
        self.note = ""
        self._gen = 0

    @property
    def level(self) -> int:
        return oza.clamp_brightness(settings.get("screen_brightness"))

    def _sender(self):
        if self._send is None:
            from . import screenfeed
            self._send = screenfeed.usb_sender()
        return self._send

    def frames(self):
        return [oza.brightness_frame(self.level)]

    def push(self) -> bool:
        """Send the saved level now (blocking). -> True if the keyboard took it."""
        with self._lock:
            try:
                self._sender()(self.frames())
            except Exception as e:             # keyboard not connected, other firmware: try again later
                self.pending = True
                self.note = str(e)
                return False
            self.pending = False
            self.note = "Screen brightness %d %%." % self.level
            return True

    def read_back(self):
        """Ask the screen for its level (blocking) and adopt it as the saved level, so the slider can follow a change
        made with the keyboard keys or the screen menu. -> the level, or None if the screen did not answer."""
        try:
            v = (self._read or _read_usb)()
        except Exception as e:
            self.note = str(e)
            return None
        if v is None:
            return None
        v = oza.clamp_brightness(v)
        settings.update(screen_brightness=v)
        self._gen += 1                        # a pending start() retry must not send the old level over it
        self.pending = False
        return v

    def set(self, percent, background: bool = True) -> int:
        """Save a new level and send it (on a thread unless background is False). -> the level."""
        v = oza.clamp_brightness(percent)
        settings.update(screen_brightness=v)
        self.pending = True
        self._gen += 1
        if background:
            threading.Thread(target=self.push, daemon=True, name="openzoom-bright").start()
        else:
            self.push()
        return v

    def start(self):
        """At app start: send the saved level, trying again a few times while the keyboard is not there."""
        gen = self._gen

        def run():
            for _ in range(RETRIES):
                if gen != self._gen or self.push():       # a newer set() took over, or it worked
                    return
                self._sleep(RETRY_S)
        threading.Thread(target=run, daemon=True, name="openzoom-bright-start").start()

    def wrap(self, send):
        """A sender for the live feed that first sends the level whenever the screen may have lost it (the first
        frame, and the first one after a failure)."""
        def wrapped(frames):
            if self.pending:
                frames = self.frames() + list(frames)
            try:
                send(frames)
            except Exception:
                self.pending = True
                raise
            self.pending = False
        for name in ("cover", "page"):                       # these go their own way (screenfeed.Feeder)
            if hasattr(send, name):
                setattr(wrapped, name, getattr(send, name))
        return wrapped


def _read_usb():
    from . import hid as hidt, weather
    with weather._send_lock:
        path = hidt.find_raw_path()
        if not path:
            raise oza.OzaError("Keyboard not found (USB cable).")
        t = hidt.Transport(path)
        try:
            link = oza.UsbLink(t)
            if not oza.is_openzoom_screen(link):
                raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
            return oza.get_brightness(link)
        finally:
            t.close()


_sync = None


def sync() -> BrightnessSync:
    global _sync
    if _sync is None:
        _sync = BrightnessSync()
    return _sync
