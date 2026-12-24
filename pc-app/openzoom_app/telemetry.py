# SPDX-License-Identifier: GPL-3.0-or-later
"""The car's speed, from games that share it: for less steering at high speed. Read only, on this PC only.

- Assetto Corsa, Competizione and EVO: shared memory, nothing to set up.
- Forza ("Data Out"), BeamNG.drive and Live for Speed ("OutGauge"), DiRT Rally 2.0 (extradata=3): the game sends it over UDP to
  127.0.0.1, port PORT, once that is switched on in the game. The formats are told apart by the size of a packet."""
import math
import os
import socket
import struct
import time

PORT = 20777
STALE_S = 1.0
FORZA = (232, 311, 324, 331)                     # the first fields are the same in all of them
MEMORY = ("Local\\acpmf_physics", "Local\\acevo_pmf_physics")


def parse(d):
    """Speed in km/h from a UDP packet, or None."""
    n = len(d)
    if n in (92, 96):
        v = abs(struct.unpack_from("<f", d, 12)[0])
    elif n == 264:
        v = abs(struct.unpack_from("<f", d, 28)[0])
    elif n in FORZA:
        if not struct.unpack_from("<i", d)[0]:   # in a menu
            return None
        v = math.sqrt(sum(x * x for x in struct.unpack_from("<3f", d, 32)))
    else:
        return None
    return v * 3.6 if v * 3.6 < 1000 else None    # also drops "not a number"


def parse_memory(d):
    """(packet number, km/h) from the start of Assetto Corsa's physics page."""
    v = struct.unpack_from("<f", d, 28)[0]
    return struct.unpack_from("<i", d)[0], v if 0 <= v < 1000 else None


def limit(kmh, fast):
    """Largest steering angle in percent: all of it up to 60 km/h, then evenly down to `fast` at 200 km/h."""
    k = min(1.0, max(0.0, (kmh - 60) / 140))
    return max(10, min(100, round(100 - k * (100 - fast))))


class _Memory:
    """Read access to a game's shared memory, only while the game has it open (nothing is created)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.c = ctypes
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenFileMappingW.argtypes, k.OpenFileMappingW.restype = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR), wintypes.HANDLE
        k.MapViewOfFile.argtypes, k.MapViewOfFile.restype = (wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t), ctypes.c_void_p
        k.UnmapViewOfFile.argtypes = (ctypes.c_void_p,)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)

    def read(self, name, size=32):
        h = self.k.OpenFileMappingW(4, False, name)              # FILE_MAP_READ
        if not h:
            return None
        try:
            p = self.k.MapViewOfFile(h, 4, 0, 0, size)
            if not p:
                return None
            try:
                return self.c.string_at(p, size)
            finally:
                self.k.UnmapViewOfFile(p)
        finally:
            self.k.CloseHandle(h)


class Speed:
    """start(), then read() some times a second, stop(). read() -> km/h or None when no game tells."""

    def __init__(self, port=PORT, memory=None, clock=time.monotonic):
        self.port, self.clock = port, clock
        self.sock, self.problem = None, ""
        self.memory = memory
        self.last, self.at, self.packet = None, 0.0, {}

    def start(self):
        if self.sock is not None:
            return
        self.last, self.problem = None, ""
        if self.memory is None and os.name == "nt":
            self.memory = _Memory().read
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.bind(("127.0.0.1", self.port))
            s.setblocking(False)
            self.sock = s
        except OSError:
            s.close()
            self.problem = "Another program already uses port %d." % self.port

    def stop(self):
        if self.sock is not None:
            self.sock.close()
        self.sock, self.last = None, None

    def _got(self, kmh):
        if kmh is not None:
            self.last, self.at = kmh, self.clock()

    def read(self):
        for _ in range(200 if self.sock else 0):                  # everything that came in; the newest counts
            try:
                self._got(parse(self.sock.recvfrom(2048)[0]))
            except (BlockingIOError, ConnectionResetError):
                break
            except OSError:
                break
        for name in MEMORY if self.memory else ():
            d = self.memory(name)
            if d:
                n, kmh = parse_memory(d)
                if n != self.packet.get(name):                    # the number stands still while the game is paused or gone
                    self.packet[name] = n
                    self._got(kmh)
        return self.last if self.last is not None and self.clock() - self.at < STALE_S else None
