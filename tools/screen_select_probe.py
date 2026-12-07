#!/usr/bin/env python3
"""Probe: status reads and page-select commands to the screen module over BLE (no flash writes).
Usage: python -I tools/screen_select_probe.py status | seq
SPDX-License-Identifier: GPL-3.0-or-later"""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom_ble_upload as z

CMDS = [("09 01 01", bytes([9, 1, 1])), ("09 01 02", bytes([9, 1, 2])),
        ("09 07 00 00 FF FC (select custom GIF)", bytes([9, 7, 0, 0, 0xFF, 0xFC]))]


async def status(link):
    r = await link.cmd(z.STATUS_CMD, lambda r: len(r) == 14 and r[9] == 20)
    return r.hex() if r else None


async def main(mode):
    from bleak import BleakClient
    addr = await z.find_device(None)
    async with BleakClient(addr, timeout=20) as c:
        link = z.Link(c)
        await link.start()
        print("status now:", await status(link), flush=True)
        if mode == "seq":
            for name, p in CMDS:
                await link.c.write_gatt_char(z.CMD_CHAR, z.full_packet(p), response=True)
                try:
                    r = await asyncio.wait_for(link.q.get(), 3)
                    print(name, "-> reply", r.hex(), flush=True)
                except asyncio.TimeoutError:
                    print(name, "-> no reply", flush=True)
                await asyncio.sleep(6)
                print("  status after:", await status(link), flush=True)

asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "status"))
