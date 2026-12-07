"""Background presence watcher for the keyboard's raw-HID interface (never touches the UI thread)."""
import threading


class Watcher:
    """Calls probe() every `interval` seconds on a daemon thread; `present` is the last result (bool)."""

    def __init__(self, probe, interval=2.0):
        self.probe, self.interval = probe, interval
        self.present = False
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self.running:
            return
        self._stop.set()  # make sure a thread that is still winding down exits; each run gets its own event
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(self._stop,), daemon=True, name="hid-watch")
        self._thread.start()

    def stop(self):
        self._stop.set()

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def _run(self, stop):
        while not stop.is_set():
            try:
                self.present = bool(self.probe())
            except Exception:
                self.present = False
            stop.wait(self.interval)


def next_action(enabled, present, connected, busy):
    """What the Keyboard tab should do now: 'connect', 'disconnect' or None."""
    if busy:
        return None
    if connected and not present:
        return "disconnect"       # unplugged (always handled, even when auto-connect was switched off)
    if enabled and present and not connected:
        return "connect"
    return None
