#!/usr/bin/env python3
"""Asks the radio module whether it has a command that sets the battery level it reports to Bluetooth hosts.

No such command is known. This tries guessed names, one at a time, and says how the module answers. The module's firmware is closed,
so a guess could in principle do something else; if Bluetooth misbehaves afterwards, unplug the cable and switch the keyboard off
and on. Needs a keyboard firmware built with ZD_BATPROBE=yes, plugged in by cable with the app closed.

    python tools/batprobe.py            lists the guesses
    python tools/batprobe.py 1 37       sends guess 1 with the value 37

After an "OK", look at the battery level in the computer's Bluetooth settings (switch to Bluetooth; it may take a minute)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))

GUESSES = ("BATSTATE", "BATLEVEL", "BATTERY", "BATT", "BAT")    # the same list as wireless_radio.c
VALUE_ID = 18
STATES = {0: "nothing sent", 1: "no answer yet", 2: "OK: the module took it", 3: "ERROR: the module does not know it", 4: "no answer"}


def run(via, which, percent, channel, wait=time.sleep):
    """-> the module's answer to guess `which`, as text."""
    via.custom_set(channel, VALUE_ID, which, percent)
    for _ in range(20):
        wait(0.1)
        state = via.custom_get(channel, VALUE_ID)[3]
        if state != 1:
            break
    return STATES.get(state, "state %d" % state)


def main(argv):
    if len(argv) != 2 or not all(a.isdigit() for a in argv) or int(argv[0]) >= len(GUESSES) or int(argv[1]) > 100:
        print(__doc__)
        for i, name in enumerate(GUESSES):
            print("  %d  AT+%s=<percent>" % (i, name))
        return 2
    from openzoom_app import hid, hid_guard, via as V
    path = hid.find_raw_path()
    if not path:
        print("Keyboard not found. Plug it in with the USB cable.")
        return 1
    tr = hid_guard.open_transport(path)
    try:
        print("AT+%s=%s -> %s" % (GUESSES[int(argv[0])], argv[1], run(V.Via(tr), int(argv[0]), int(argv[1]), V.CH_TOOL)))
    except V.ViaError:
        print("The keyboard did not take it: firmware without ZD_BATPROBE=yes, or the radio was busy (try again).")
        return 1
    finally:
        hid_guard.close_transport(tr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
