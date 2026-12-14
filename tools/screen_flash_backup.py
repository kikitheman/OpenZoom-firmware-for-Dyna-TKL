#!/usr/bin/env python3
"""READ-ONLY backup of the screen module's whole flash over its Bluetooth LE OTA service (opcode 6, READ_DATA).

Why: before anything is ever written to the screen module (new firmware, patched firmware) the stock content must exist twice
and match, including the user GIF slots and the settings above the firmware. An earlier dump covered only the first 512 KB.
This tool reads 0 to --end (default 16 MB) in chunks, can resume, and writes <out> plus <out>.sha256. Run it twice and compare.

Command used (nothing else is ever sent):  06 06 00 <address u32 LE> <length u16 LE>  on the OTA write characteristic;
the reply notification has a 10-byte header, then the data is read from the OTA read characteristic.
Needs: bleak, the keyboard on (screen module advertising), the phone app closed. Takes a long time (about 10 to 30 minutes
per 16 MB is the estimate; not measured).
Status: written 2026-12-14, NOT yet run. The dump contains Bluetooth pairing keys and vendor code: keep it private, never commit.
Usage:  python -I tools/screen_flash_backup.py out.bin [--end 0x1000000] [--address AA:BB:..]
SPDX-License-Identifier: GPL-3.0-or-later"""
import argparse
import asyncio
import hashlib
import os
import struct
import sys

SERVICE = "02f00000-0000-0000-0000-00000000fe00"
CH_READ = "02f00000-0000-0000-0000-00000000ff00"
CH_WRITE = "02f00000-0000-0000-0000-00000000ff01"
CH_NOTIFY = "02f00000-0000-0000-0000-00000000ff02"
CHUNK = 240  # never more: no bounds check in the module (docs/investigation-screen-firmware.md)


async def find(address):
    from bleak import BleakScanner
    if address:
        return address
    found = await BleakScanner.discover(timeout=8, return_adv=True)
    for a, (dev, adv) in found.items():
        if SERVICE in [u.lower() for u in (adv.service_uuids or [])] or (dev.name or "") == "ZOOM TKL DYNA":
            return dev.address
    raise SystemExit("Screen module not found. Is the keyboard on, and the phone app closed?")


async def main(out, end, address, op=6):
    from bleak import BleakClient
    have = os.path.getsize(out) if os.path.exists(out) else 0
    have -= have % CHUNK
    mode = "r+b" if have else "wb"
    q = asyncio.Queue()
    async with BleakClient(await find(address), timeout=20) as c:
        await c.start_notify(CH_NOTIFY, lambda _, d: q.put_nowait(bytes(d)))
        print("connected; resuming at 0x%X" % have if have else "connected", flush=True)
        with open(out, mode) as f:
            f.seek(have)
            addr = have
            while addr < end:
                n = min(CHUNK, end - addr)
                while not q.empty():
                    q.get_nowait()
                await c.write_gatt_char(CH_WRITE, bytes([op, 6, 0]) + struct.pack("<IH", addr, n), response=True)
                head = await asyncio.wait_for(q.get(), 5)
                data = bytes(await c.read_gatt_char(CH_READ))
                if len(data) != n or head[:2] != bytes([0, op]):
                    raise SystemExit("Unexpected reply at 0x%X (got %d bytes, header %s). Stopping; run again to resume." % (addr, len(data), head.hex()))
                f.write(data)
                addr += n
                if addr % 0x10000 == 0:
                    f.flush()
                    print("  0x%06X" % addr, flush=True)
    h = hashlib.sha256(open(out, "rb").read()).hexdigest()
    open(out + ".sha256", "w").write("%s *%s\n" % (h, os.path.basename(out)))
    print("done, %d bytes, sha256 %s" % (os.path.getsize(out), h))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--end", type=lambda s: int(s, 0), default=0x1000000)
    ap.add_argument("--address")
    ap.add_argument("--rom", action="store_true",
                    help="read the 128 KB boot ROM at 0x0 with opcode 8 (READ_MEM); only this range: other addresses can hard-fault")
    a = ap.parse_args()
    if a.rom:
        asyncio.run(main(a.out, 0x20000, a.address, op=8))
    else:
        asyncio.run(main(a.out, a.end, a.address))
