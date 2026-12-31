"""Linux raw-HID transport through /dev/hidraw (no extra packages). Usage page 0xFF60 / usage 0x61.

Same interface as hid_win: find_raw_path() and Transport(path).exchange(bytes32) -> bytes32.
The keyboard's raw-HID interface has no report ID, so exactly 32 bytes are written and read.
Needs read/write access to the hidraw node: see docs/linux.md (udev rule).
Written without access to a Linux machine with the keyboard: tested only against fake sysfs data.
"""
import errno
import glob
import os
import select
import time

from .via import TransportError, LostError, Reconnects, REPORT, foreign, same_path

VID, PID = 0x5542, 0xC987  # stock ID, still used by the firmware today
IDS = ((0x5542, 0xC987), (0x1209, 0xCA75), (0xFEED, 0x4846))  # also accepts the pid.codes ID (1209:CA75) the project has requested, and our Hall Effect board (zoom_dyna_he)
USAGE_PAGE, USAGE = 0xFF60, 0x61
SYS = "/sys/class/hidraw"
_DESC_MARK = bytes([0x06, 0x60, 0xFF, 0x09, 0x61])  # Usage Page (0xFF60), Usage (0x61)


def _read(path, mode="rb"):
    try:
        with open(path, mode) as f:
            return f.read()
    except OSError:
        return None


def _matches(sysdir):
    """True when this hidraw node is the VIA raw interface of our keyboard."""
    uevent = _read(os.path.join(sysdir, "device", "uevent"), "r") or ""
    wants = ["HID_ID=0003:%08X:%08X" % i for i in IDS]
    if not any(w in uevent.upper() for w in wants):
        return False
    desc = _read(os.path.join(sysdir, "device", "report_descriptor")) or b""
    return _DESC_MARK in desc


def find_raw_path(sys_root=SYS):
    """Path of the VIA raw-HID interface (/dev/hidrawN), or None."""
    return next(iter(find_raw_paths(sys_root)), None)


def find_raw_paths(sys_root=SYS):
    """Every keyboard's VIA raw-HID interface."""
    return ["/dev/" + os.path.basename(d) for d in sorted(glob.glob(os.path.join(sys_root, "hidraw*"))) if _matches(d)]


class Transport(Reconnects):
    def __init__(self, path, timeout=1.0):
        self.timeout = timeout
        self._xlock = __import__("threading").RLock()     # one request and its answer at a time, whichever thread asks
        self.fd = None
        self._open_at(path)

    def _find(self):
        return same_path(self.path, find_raw_paths())

    def _open_at(self, path):
        try:
            self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
            self.path = path
        except OSError as e:
            hint = " Add the udev rule from docs/linux.md." if e.errno in (errno.EACCES, errno.EPERM) else ""
            raise TransportError("Cannot open the keyboard (%s).%s" % (e.strerror, hint))

    def close(self):
        self._shut = True
        self._release()

    def _release(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def _drain(self, max_reports=16):
        """Discard reports the keyboard sent on its own, so the next one read answers our request."""
        for _ in range(max_reports):
            if not select.select([self.fd], [], [], 0)[0]:
                return
            try:
                os.read(self.fd, REPORT + 1)
            except OSError:
                return

    def write(self, data: bytes) -> bool:
        """Send one report without waiting for an answer (oza.UsbLink reads the answers itself)."""
        if self.fd is None:
            return False
        try:
            os.write(self.fd, bytes(data[:REPORT]).ljust(REPORT, b"\0"))
            return True
        except OSError:
            return False

    def read(self, timeout_s: float):
        """Next report from the keyboard, None after timeout_s, b"" if the read failed (unplugged)."""
        if self.fd is None:
            return b""
        end = time.monotonic() + timeout_s
        while True:
            left = end - time.monotonic()
            if left <= 0 or not select.select([self.fd], [], [], left)[0]:
                return None
            try:
                d = os.read(self.fd, REPORT + 1)
            except BlockingIOError:
                continue
            except OSError:
                return b""
            return d[1:] if len(d) == REPORT + 1 else d

    def _exchange(self, data: bytes) -> bytes:
        if self.fd is None:
            raise LostError("The keyboard is not open.")
        self._drain()
        try:
            os.write(self.fd, bytes(data[:REPORT]).ljust(REPORT, b"\0"))
        except OSError:
            raise LostError("Write to the keyboard failed (was it unplugged?).")
        end = time.monotonic() + self.timeout
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise TransportError("The keyboard did not answer.")
            if not select.select([self.fd], [], [], left)[0]:
                continue
            try:
                d = os.read(self.fd, REPORT + 1)
            except BlockingIOError:
                continue
            except OSError:
                raise LostError("Read from the keyboard failed (was it unplugged?).")
            if not d:
                raise LostError("Read from the keyboard failed (was it unplugged?).")
            d = d[1:] if len(d) == REPORT + 1 else d
            if not foreign(data, d):
                return d
