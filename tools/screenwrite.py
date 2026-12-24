"""Writes the OpenZoom screen firmware (an openzoom_screen_*.bin) to the screen module, from the command line.

    python tools/screenwrite.py path\\to\\openzoom_screen_v5.bin

Same steps as the app's "Update screen firmware" (pc-app/openzoom_app/screenflash.py): start this; the
screen restarts by itself, or this asks you to take the top half of the keyboard off and put it back on within 2 minutes. Run it as ONE long-lived process in a window you leave open. Do not start it with
& inside a shell that exits and do not kill it: a killed write leaves the keyboard's screen session open (Ctrl+C is fine, it
ends the session and closes the keyboard handle). Only one copy can run (lock file in the temp folder)."""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pc-app"))

LOCK_NAME = "openzoom_screenwrite.lock"


def lock_path():
    return os.path.join(tempfile.gettempdir(), LOCK_NAME)


def pid_alive(pid):
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = ctypes.c_void_p
        h = k32.OpenProcess(0x1000, False, pid)             # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5             # access denied: it exists
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k32.CloseHandle(ctypes.c_void_p(h))
        return bool(ok) and code.value == 259               # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def acquire_lock(path=None, alive=pid_alive, pid=None):
    """-> the lock file path. Raises RuntimeError when another live process holds it; a lock of a dead PID is replaced."""
    path = path or lock_path()
    pid = os.getpid() if pid is None else pid
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                with open(path) as f:
                    other = int(f.read().strip() or 0)
            except (OSError, ValueError):
                other = 0
            if other and other != pid and alive(other):
                raise RuntimeError("Another screen write is running (process %d). Wait for it to end." % other)
            try:
                os.remove(path)                              # stale: its process is gone
            except OSError:
                pass
            continue
        with os.fdopen(fd, "w") as f:
            f.write(str(pid))
        return path
    raise RuntimeError("Could not take the lock file %s." % path)


def release_lock(path):
    try:
        with open(path) as f:
            if int(f.read().strip() or 0) != os.getpid():
                return
        os.remove(path)
    except (OSError, ValueError):
        pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    from openzoom_app import hid, hid_guard, screenflash as F
    with open(argv[0], "rb") as f:
        image = f.read()
    try:
        lock = acquire_lock()
    except RuntimeError as e:
        print(e)
        return 1
    print("Run this as ONE long-lived process (leave this window open until it says Done). Do not start it with & in a shell that")
    print("exits and do not kill it. Ctrl+C is safe: it ends the keyboard's screen session and closes the keyboard.")
    hid_guard.install_signals()
    last = [None, None]

    def progress(frac, text):
        head = text.split("\n")[0]
        key = (round(frac * 100), head if frac else head.split("(")[0])        # the countdown does not print every tick
        if key != tuple(last):
            last[:] = key
            print("%3d%%  %s" % (key[0], head), flush=True)
    try:
        path = hid.find_raw_path()
        if not path:
            print("Keyboard not found (USB cable).")
            return 1
        t = hid_guard.open_transport(path)
        try:
            print(F.flash(t, image, progress, None, F.backup_dir()))
        finally:
            hid_guard.close_transport(t)
        return 0
    except F.FlashError as e:
        print("FAILED: %s" % e)
        return 1
    except (KeyboardInterrupt, SystemExit):
        print("Interrupted: the keyboard's screen session was ended and the keyboard closed. Run it again to finish.")
        return 130
    finally:
        release_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
