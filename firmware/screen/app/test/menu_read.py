"""Reads the frame times of the page menu's test build (MENU=1 BLE=1 sh build.sh; menu.h) over the keyboard's USB cable.

    python firmware/screen/app/test/menu_read.py

It only asks. Close the OpenZoom app first: one program at a time on the cable. Test steps: docs/ux-screen-menus.md."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "pc-app"))

WAYS = ("List", "Knob")


def report(get):
    """get(n) -> the 32-bit answer to 0x78 00 F2 n. -> lines of text."""
    te = get(0xF0)
    out = ["panel refresh: " + ("%.2f ms (%.1f a second)" % (te / 1e3, 1e6 / te) if te else "no signal seen"),
           "%-16s %6s %8s %10s %9s %9s %9s %9s   (longest, ms)" % ("layout", "runs", "frames", "frame gap", "one frame", "turning", "prepare", "key")]
    for k, name in enumerate(WAYS):
        gap, send, prep, key, frames, runs, turn, ground, signs, wait = (get(k << 4 | f) for f in range(10))
        out.append("%-16s %6d %8d %10.1f %9.1f %9.1f %9.1f %9.1f" % (name, runs, frames, gap / 10, send / 10, turn / 10, prep / 10, key / 10) if runs else "%-16s not tried" % name)
        if runs:
            out.append("  of one turning frame: ground %.1f, signs and letters %.1f, display %.1f, rest %.1f" % (ground / 10, signs / 10, wait / 10, (turn - ground - signs - wait) / 10))
    return out + ["prepare and key: of the last run"]


def main():
    from openzoom_app import hid, oza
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

        def ask(n):
            for _ in range(4):
                st = oza._status(link.request(oza.CMD_FAST, bytes((0, 0xF2, n)), timeout=1.5))
                if st:
                    return st[1] if st[0] == 0 else None
            raise SystemExit("The screen did not answer.")
        if ask(0xF0) is None:
            print("Not the test build of the menu: it has no such numbers.")
            return 1
        print("\n".join(report(ask)))
        return 0
    finally:
        t.close()


if __name__ == "__main__":
    sys.exit(main())
