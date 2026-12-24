# SPDX-License-Identifier: GPL-3.0-or-later
"""Measurements on the HE test board (firmware/qmk/keyboards/openzoom/he_test), Windows, no extra packages.

  he_test.py live                 levels of the 4 keys, until Ctrl+C
  he_test.py report [FILE]        noise, start-up and switching times; keys up, hands off (about 5 seconds)
  he_test.py record SECONDS FILE  every reading to a CSV file: press a key slowly while it runs
  he_test.py rest                 measure the rest levels again, keys up
  he_test.py set NAME VALUE       until the next reset; names: see SETTINGS
"""
import math
import queue
import struct
import sys
import threading
import time

SETTINGS = ("press", "release", "on_us", "sample", "lights", "typing", "contact_us", "average")
SAMPLE_CLOCKS = (1.5, 7.5, 13.5, 28.5, 41.5, 55.5, 71.5, 239.5)
LIGHTS = ("lights off", "lights on", "light data running")
MV = 3300 / 4095  # supply taken as 3.3 V; sensor and converter share it
MV_PER_MT = 30  # TMAG5253BA2 at 3.3 V
EDGE = 16


class Usb:
    def __init__(self):
        import ctypes
        import winhid
        self.c, self.w = ctypes, winhid
        winhid.IDS = ((0xFEED, 0x4845),)  # only this board, never the keyboard
        for path in winhid.devices():
            h, caps = winhid.open_dev(path)
            if h and caps.UsagePage == 0xFF60:
                self.h, self.n, self.q = h, caps.InLen, queue.Queue()
                threading.Thread(target=winhid.reader, args=(h, caps.InLen, self.q.put, threading.Event()), daemon=True).start()
                return
            if h:
                winhid.k32.CloseHandle(winhid.W.HANDLE(h))
        sys.exit("HE test board not found. Is it plugged in and flashed?")

    def ask(self, data):
        got = self.w.W.DWORD()
        if not self.w.k32.WriteFile(self.w.W.HANDLE(self.h), bytes([0]) + data, self.n, self.c.byref(got), None):
            sys.exit("the board went away")
        try:
            return self.q.get(timeout=3)[1:33]
        except queue.Empty:
            sys.exit("the board does not answer")


class Board:
    def __init__(self, link):
        self.link = link
        info = self.ask(1)
        if info[1] != 1 or info[2] != 4:
            sys.exit("this tool does not know the firmware on the board")
        self.khz = struct.unpack_from("<H", info, 3)[0]
        self.settings = dict(zip(SETTINGS, struct.unpack_from("<8H", info, 5)))

    def ask(self, *data):
        r = self.link.ask(bytes(data).ljust(32, b"\0"))
        if r[0] != data[0]:
            sys.exit("the board refused the command")
        return r

    def set(self, name, value):
        r = self.ask(6, SETTINGS.index(name), value & 255, value >> 8)
        self.settings = dict(zip(SETTINGS, struct.unpack_from("<8H", r, 5)))

    def live(self, rest=False):
        v = struct.unpack_from("<10H2B", self.ask(7 if rest else 2), 1)
        return {"level": v[:4], "rest": v[4:8], "half": v[8], "scan": v[9], "contacts": v[10], "pressed": v[11]}

    def noise(self, key, bursts=16):
        """Mean, standard deviation and peak to peak in mV. key 255: fixed half-supply level."""
        n, total, squares, low, high = struct.unpack_from("<IQQHH", self.ask(3, key, bursts), 1)
        return total / n * MV, math.sqrt(max(0, squares * n - total * total)) / n * MV, (high - low) * MV

    def curve(self, kind, key):
        self.ask(4, kind, key)
        out = {}
        for at in list(range(0, 242, 14)) + [242]:
            out.update(enumerate(struct.unpack_from("<14H", self.ask(5, at), 2), at))
        return [out[i] for i in range(256)]

    def sample_us(self):
        return (SAMPLE_CLOCKS[self.settings["sample"]] + 12.5) * 1000 / self.khz


def settled(curve, step, within):
    """Time after the edge until the level stays within so many counts of its end value, or None."""
    end = sum(curve[-32:]) / 32
    last = max((i for i, v in enumerate(curve) if abs(v - end) > within), default=EDGE - 1)
    return None if last >= 224 else (last + 1 - EDGE) * step


def report(b):
    before = dict(b.settings)
    out = ["HE test board, " + time.strftime("%Y-%m-%d %H:%M"), "settings: " + ", ".join("%s %d" % i for i in before.items()), ""]
    out.append("Noise in mV (standard deviation / peak to peak); 0.1 mm of travel is about 5.5 to 6.5 mV")
    out.append("%-22s" % "" + "".join("%-18s" % n for n in ("key 1", "key 2", "key 3", "key 4", "no sensor")))
    for mode, name in enumerate(LIGHTS):
        b.set("lights", mode)
        out.append("%-22s" % name + "".join("%-18s" % ("%.2f / %.1f" % b.noise(k)[1:]) for k in (0, 1, 2, 3, 255)))
    b.set("lights", before["lights"])
    out += ["", "Time until the level is within 3 mV of its end value, in microseconds"]
    b.set("sample", 1)
    for kind, name in enumerate(("sensor switched on", "signal switch")):
        t = [settled(b.curve(kind, k), b.sample_us(), 3 / MV) for k in range(4)]
        out.append("%-22s" % name + "".join("%-18s" % ("%.1f" % v if v is not None else "not settled") for v in t))
    b.set("sample", before["sample"])
    live = b.live()
    out += ["", "rest level in mV      " + "".join("%-18s" % ("contact closed" if r == 0xFFFF else "%.0f" % (r * MV)) for r in live["rest"])]
    out.append("half supply           %.0f mV (1650 expected)" % (live["half"] * MV))
    return "\n".join(out)


def record(b, seconds, write):
    write("ms,scan," + ",".join("key%d_mV,key%d_pressed,key%d_contact" % (k, k, k) for k in (1, 2, 3, 4)) + "\n")
    start, last, rows = time.perf_counter(), None, 0
    while (t := time.perf_counter() - start) < seconds:
        v = b.live()
        if v["scan"] == last:
            continue
        last, rows = v["scan"], rows + 1
        write("%.2f,%d," % (t * 1000, last) + ",".join("%.1f,%d,%d" % (v["level"][k] * MV, v["pressed"] >> k & 1, v["contacts"] >> k & 1) for k in range(4)) + "\n")
    return rows


def main(a):
    if not a or a[0] not in ("live", "report", "record", "rest", "set") or len(a) < {"record": 3, "set": 3}.get(a[0], 1):
        sys.exit(__doc__)
    if a[0] == "set" and (a[1] not in SETTINGS or not a[2].isdigit()):
        sys.exit("names: " + ", ".join(SETTINGS))
    b = Board(Usb())
    if a[0] == "live":
        try:
            while True:
                v = b.live()
                print("  ".join("key %d %6.0f mV %+7.1f mT%s" % (k + 1, v["level"][k] * MV, (v["level"][k] - v["half"]) * MV / MV_PER_MT,
                      " contact" if v["contacts"] >> k & 1 else " PRESSED" if v["pressed"] >> k & 1 else "        ") for k in range(4)), end="\r", flush=True)
                time.sleep(0.05)
        except KeyboardInterrupt:
            print()
    elif a[0] == "report":
        text = report(b)
        print(text)
        if len(a) > 1:
            open(a[1], "w", encoding="utf-8").write(text + "\n")
    elif a[0] == "record":
        with open(a[2], "w", encoding="utf-8") as f:
            print(record(b, float(a[1]), f.write), "readings")
    elif a[0] == "rest":
        print("rest levels in mV:", *("contact closed" if r == 0xFFFF else round(r * MV) for r in b.live(True)["rest"]))
    else:
        b.set(a[1], int(a[2]))
        print(b.settings)


if __name__ == "__main__":
    main(sys.argv[1:])
