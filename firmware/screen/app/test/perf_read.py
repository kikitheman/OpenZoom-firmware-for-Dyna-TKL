"""Reads the measuring build of the screen firmware (perf.h) over the keyboard's USB cable and prints the numbers.

    python firmware/screen/app/test/perf_read.py [seconds] [--parts]

It only asks and never writes to the module. Close the OpenZoom app first: one program at a time on the cable. It starts a new measurement, leaves the
cable alone for the given time (20 s if not given), stops the measurement and reads it. --parts also times single parts of the drawing (0x78 00 F4),
which draws on the screen for a moment. The screen's normal firmware has no such numbers; then only the older ones are printed."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "pc-app"))

KINDS = ("step of the theme", "full page", "widget check", "animation frame")
BOOT = ("display ready", "backdrop drawn", "light up", "widgets drawn", "self-test done", "main loop")
PARTS = ((0, 64, "64 KB of the theme from flash"), (0, 4, "4 KB from flash, cache empty"), (1, 4, "4 KB again, from the cache"),
         (2, 0, "one colour, pixel by pixel"), (3, 0, "backdrop"), (4, 0, "backdrop and what moves"))


def report(get):
    """get(n) -> the 32-bit answer to 0x78 00 F3 n, after the measurement was stopped. -> lines of text."""
    idle, busy, ticks = get(0x40), get(0x41), get(0x42)
    real = idle + busy
    out = ["CPU clock %d MHz, measured for %d ms, idle %.1f %%" % (get(0x46), real, 100.0 * idle / max(real, 1)),
           "the firmware's clock counted %d ms: %d ms lost (%.1f %%)" % (ticks, real - ticks, 100.0 * (real - ticks) / max(real, 1))]
    for k, name in enumerate(KINDS):
        n, total, flush, wait, poll, worst = (get(k << 4 | f) for f in range(6))
        if n:
            out.append("%-18s %5d times, %5.1f a second, mean %7.2f ms, slowest %7.2f ms | compose %6.2f, send %6.2f (of it waiting %5.2f), poll and radio %5.2f" % (
                name, n, 1000.0 * n / max(real, 1), total / n / 1e3, worst / 1e3, (total - flush - poll) / n / 1e3, flush / n / 1e3, wait / n / 1e3, poll / n / 1e3))
    lat = get(0x45)
    out.append("page change, last key frame to finished page: last %.1f ms, slowest %.1f ms" % ((lat & 0xFFFF) / 10, (lat >> 16) / 10))
    for n, name in ((0x43, "stack"), (0x44, "radio heap")):
        v = get(n)
        out.append("%s: at most %d of %d bytes used" % (name, v & 0xFFFF, v >> 16))
    out.append("start-up, ms: " + ", ".join("%s %d" % (name, get(0x50 + i)) for i, name in enumerate(BOOT)))
    return out


def main(argv):
    from openzoom_app import hid, oza
    secs = next((float(a) for a in argv if not a.startswith("-")), 20.0)
    path = hid.find_raw_path()
    if not path:
        print("Keyboard not found (USB cable).")
        return 1
    t = hid.Transport(path)
    try:
        link = oza.UsbLink(t)
        if not oza.is_openzoom_screen(link):
            print("The screen does not run the OpenZoom screen firmware.")
            return 1

        def ask(*payload):
            for _ in range(4):
                st = oza._status(link.request(oza.CMD_FAST, bytes((0,) + payload), timeout=1.5))
                if st:
                    return st[1] if st[0] == 0 else None
            raise SystemExit("The screen did not answer.")
        print("display mode %s, page draw (last | slowest << 16, 0.1 ms) %s, step %s, self-test %s, free RAM kept: first bad word or 4096 = all good: %s" % tuple(
            "%d (0x%X)" % (v, v) if v is not None else "refused" for v in (ask(c) for c in (0xFF, 0xFE, 0xF5, 0xFD, 0xF6))))
        if ask(0xF3, 0xFF) is None:
            print("Not the measuring build: no frame numbers.")
        else:
            print("Measuring for %g s ..." % secs, flush=True)
            time.sleep(secs)
            ask(0xF3, 0xFE)
            print("\n".join(report(lambda n: ask(0xF3, n))))
        if "--parts" in argv:
            for what, n, name in PARTS:
                us = ask(0xF4, what, n)
                print("%-32s %s" % (name, "refused (needs a theme page)" if us is None else "%.2f ms" % (us / 1e3)))
                time.sleep(0.5)
        return 0
    finally:
        t.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
