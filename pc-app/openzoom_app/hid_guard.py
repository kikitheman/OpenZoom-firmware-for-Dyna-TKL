"""Closes raw-HID transports even when the program is killed or interrupted (a handle that is never closed can leave the
keyboard unusable on Windows until a restart). track() a transport, untrack() it after close(); close_all() runs at exit.
install_signals() (call it from the main thread of a command line tool) turns SIGINT/SIGTERM/SIGBREAK into exceptions, so
that the try/finally blocks (screenflash.flash ends the keyboard's session there) run before the handle is closed."""
import atexit
import signal
import sys
import threading

_open = []
_lock = threading.Lock()
_atexit_done = False


def track(t):
    global _atexit_done
    with _lock:
        if t not in _open:
            _open.append(t)
        if not _atexit_done:
            _atexit_done = True
            atexit.register(close_all)
    return t


def untrack(t):
    with _lock:
        if t in _open:
            _open.remove(t)


def close_all():
    """Closes every tracked transport. Never raises."""
    with _lock:
        items, _open[:] = list(_open), []
    for t in items:
        try:
            t.close()
        except Exception:
            pass


def _handler(signum, frame):
    if signum == signal.SIGINT:
        raise KeyboardInterrupt
    raise SystemExit(128 + int(signum))


def install_signals():
    """-> the signals handled. Only works in the main thread; elsewhere it does nothing."""
    done = []
    if threading.current_thread() is not threading.main_thread():
        return done
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, _handler)
            done.append(name)
        except (ValueError, OSError):
            pass
    return done


def open_transport(path):
    """hid.Transport(path), tracked so that it is closed at exit. Close it with close_transport() (or the with block of the class)."""
    from . import applog, hid
    try:
        t = track(hid.Transport(path))
    except Exception as e:
        applog.write("link", "cannot open the keyboard: %s" % e)
        raise
    applog.write("link", "keyboard opened (%x)" % id(t))
    return t


def close_transport(t):
    from . import applog
    applog.write("link", "keyboard closed (%x)" % id(t))
    try:
        t.close()
    except Exception:
        pass
    untrack(t)
