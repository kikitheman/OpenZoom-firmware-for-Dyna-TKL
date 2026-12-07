#!/usr/bin/env python3
"""Read-mostly probe: send only the 'dial start' command (no erase, no data) with different
resource ids and print the module's reply. Looks for ids that the module accepts.
SPDX-License-Identifier: GPL-3.0-or-later"""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom_ble_upload as z


def dial_start(rid, size=1000):
    p = (bytes([0x09, 0x03, 4, 0, 8, 0, 0]) + rid.to_bytes(2, "big") + size.to_bytes(4, "big")
         + bytes([5, 0, 20]) + b"\xff" * 20)
    return z.full_packet(p)


async def main(ids):
    from bleak import BleakClient
    addr = await z.find_device(None)
    for rid in ids:
        async with BleakClient(addr, timeout=20) as c:
            link = z.Link(c)
            await link.start()
            r = await link.cmd(dial_start(rid), lambda r: len(r) == 11 and r[8] == 9 and r[9] == 4)
            print(hex(rid), "reply", r.hex() if r else None, "status byte", await z.device_status(link), flush=True)
        await asyncio.sleep(2)

if __name__ == "__main__":
    ids = [int(x, 16) for x in sys.argv[1:]] or [0xFFFC, 0xFFFE, 0xFFFD, 0xFFFB, 0xFFFA, 0xFFFF]
    asyncio.run(main(ids))
