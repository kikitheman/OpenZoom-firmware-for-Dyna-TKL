#!/usr/bin/env python3
"""Probe: does anything we send to the screen module over its own Bluetooth LE link reach the keyboard MCU?

Question: could the PC app tell the keyboard which program is in front through the screen module (PC -> BLE -> screen
module -> UART5 -> keyboard MCU) when the keyboard itself is on Bluetooth / 2.4 GHz? The screen module sends the MCU a frame about
every 2 s, and stock firmware also reacts to a frame 0x33 (value 1 or 2). This tool reads the frame counter and the last
frame the MCU received (USB diagnostics, the same as `winhid.py screen`) while it sends harmless commands over BLE, and prints
which command, if any, changed what the MCU receives.

Needs: the keyboard on the USB cable (for the diagnostics), the screen module's Bluetooth free (phone app closed), Windows,
`pip install bleak`. It only uses commands already used by the app or by screen_select_probe.py (status read, time sync,
page select); no flash writes. Page select changes the page the screen shows; press the knob / Fn keys to go back.
Usage:  python -I tools/screen_relay_probe.py [--quiet-seconds 12]
Status: written 2026-12-14, NOT yet run on hardware.
SPDX-License-Identifier: GPL-3.0-or-later"""
import argparse
import asyncio
import ctypes as C
import ctypes.wintypes as W
import datetime
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winhid as H
import zoom_ble_upload as Z


def query(mi_path_in, mi_path_out, code, want, wait=0.6):
    """Send diagnostic request `code` (0x1D state, 0x1E last frame) and return the reply bytes or None."""
    h, caps = mi_path_in
    wh, _ = mi_path_out
    replies, stop = [], threading.Event()
    t = threading.Thread(target=H.reader, args=(h, caps.InLen, replies.append, stop), daemon=True)
    t.start()
    pkt = bytes([0, code]) + bytes(31)
    H.k32.WriteFile(W.HANDLE(wh), pkt, len(pkt), C.byref(W.DWORD()), None)
    time.sleep(wait)
    stop.set()
    H.k32.CancelIoEx(W.HANDLE(h), None)
    t.join(1)
    for r in replies:
        if r[1] == want:
            return bytes(r)
    return None


class Diag:
    def __init__(self):
        p = H.find(1)
        if not p:
            raise SystemExit("Keyboard diagnostics not found. Plug the keyboard in with the USB cable.")
        self.rd, self.wr = H.open_dev(p), H.open_dev(p)

    def sample(self):
        """(frames received from the screen so far, last frame hex)"""
        s = query(self.rd, self.wr, 0x1D, 0x1D)
        last = query(self.rd, self.wr, 0x1E, 0x1E)
        frames = (s[7] | s[8] << 8) if s else None
        lf = bytes(last[3:3 + last[2]]).hex(" ") if last else None
        return frames, lf


async def watch(diag, seconds, label):
    """Sample for `seconds`; return the list of distinct last frames seen and the frame count change."""
    f0, l0 = diag.sample()
    seen = [l0]
    end = time.time() + seconds
    while time.time() < end:
        await asyncio.sleep(0.2)
        f, lf = diag.sample()
        if lf not in seen:
            seen.append(lf)
    f1 = diag.sample()[0]
    print("%-34s frames %s -> %s, distinct last frames: %d" % (label, f0, f1, len(seen)), flush=True)
    for s in seen:
        print("      ", s, flush=True)
    return f0, f1, seen


async def main(quiet):
    diag = Diag()
    print("Baseline: nothing sent over BLE, %d s" % quiet, flush=True)
    base = await watch(diag, quiet, "baseline")
    from bleak import BleakClient
    addr = await Z.find_device(None)
    results = []
    async with BleakClient(addr, timeout=20) as c:
        link = Z.Link(c)
        await link.start()
        steps = [
            ("status read (00 13 00)", Z.STATUS_CMD),
            ("time sync (now)", Z.time_packet(datetime.datetime.now())),
            ("page select 09 01 01", Z.full_packet(bytes([9, 1, 1]))),
            ("page select 09 01 02", Z.full_packet(bytes([9, 1, 2]))),
        ]
        for name, pkt in steps:
            await c.write_gatt_char(Z.CMD_CHAR, pkt, response=True)
            res = await watch(diag, 6, name)
            results.append((name, res))
    print("\nSummary (compare with the baseline frame set):", flush=True)
    base_set = set(base[2])
    for name, (f0, f1, seen) in results:
        new = [s for s in seen if s not in base_set]
        extra = (f1 - f0) if f0 is not None and f1 is not None else None
        print("  %-26s new frame contents: %s; frames in the window: %s" % (name, new or "none", extra))
    print("\nA step that produces a new frame content (or a 0x33 frame, first byte after A5) that follows the BLE command is a"
          "\npossible channel. If every step only repeats the baseline frames, the screen module does not relay BLE to the MCU.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet-seconds", type=int, default=12)
    a = ap.parse_args()
    asyncio.run(main(a.quiet_seconds))
