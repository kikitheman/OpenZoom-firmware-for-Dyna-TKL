#!/usr/bin/env python3
"""OpenZoom BLE image/GIF uploader for the Zoom TKL Dyna screen module.

Talks to the screen module's own BLE radio (the one the phone app uses), so it
works with any keyboard firmware, stock or OpenZoom. The protocol below was
worked out independently for interoperability; no vendor code is included.

Usage:
  python tools/zoom_ble_upload.py scan
  python tools/zoom_ble_upload.py info                      # read-only status query
  python tools/zoom_ble_upload.py upload pic.gif [--speed 5] [--dry-run] [--address XX:..]
  python tools/zoom_ble_upload.py sync-time                 # set the screen clock to this PC's time
  python tools/zoom_ble_upload.py gui                       # small window (pick file, upload)

Needs: pip install bleak pillow
Never sends OTA or reset commands. Upload rewrites only the screen's user
image area (what the phone app does).
"""
import argparse
import asyncio
import sys

SERVICE = "1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa"
CMD_CHAR = "1f400001-aab4-14a3-f1ba-f61f35cddbaa"    # commands (write)
NOTIFY_CHAR = "1f400002-aab4-14a3-f1ba-f61f35cddbaa"  # replies (notify)
DATA_CHAR = "1f400003-aab4-14a3-f1ba-f61f35cddbaa"   # bulk image data (write)
NAME = "ZOOM TKL DYNA"

WIDTH, HEIGHT = 320, 172
MAX_FRAMES = 9
BLOCK = 4096
CHUNK = 243


def xor(b):
    x = 0
    for v in b:
        x ^= v
    return x


def full_packet(payload: bytes) -> bytes:
    """88 00 00 | len(4,BE) | xor | payload"""
    return b"\x88\x00\x00" + len(payload).to_bytes(4, "big") + bytes([xor(payload)]) + payload


def rgb565(img) -> bytes:
    out = bytearray()
    for r, g, b in img.convert("RGB").getdata():
        v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        out += bytes((v >> 8, v & 255))
    return bytes(out)


def load_frames(path):
    from PIL import Image, ImageSequence
    im = Image.open(path)
    frames = [f.copy().convert("RGB") for f in ImageSequence.Iterator(im)]
    if len(frames) > MAX_FRAMES:  # evenly sample, like the phone app
        step = len(frames) / MAX_FRAMES
        frames = [frames[int(i * step)] for i in range(MAX_FRAMES)]
    out = []
    for f in frames:
        w, h = f.size
        scale = max(WIDTH / w, HEIGHT / h)  # cover, then centre-crop
        f = f.resize((max(WIDTH, round(w * scale)), max(HEIGHT, round(h * scale))))
        w, h = f.size
        l, t = (w - WIDTH) // 2, (h - HEIGHT) // 2
        out.append(f.crop((l, t, l + WIDTH, t + HEIGHT)))
    return out


def le32(v):
    return v.to_bytes(4, "little")


def build_image_blob(frames, speed: int) -> bytes:
    n = len(frames)
    head = bytearray(28)
    head[0:12] = bytes([0, 0x44, 0x4C, 0x58, 0xFC, 0xFF, 0, 0, 0x60, 0x01, 3, 0])
    head[12] = n
    head[15] = 1
    head = bytes(head) + b"\xff" * 324  # 352 bytes
    size = bytes([1, 0x40, 0, 0xAC])    # 320 x 172 big endian
    t1 = bytes([21, 1, 0, 0, 0, 0, 0, 1, 0, 0]) + size + bytes(14)
    t2 = bytes([20, 3, 0, 1, 11 - speed, 0, 0, n, 0, 0]) + size + bytes(14)
    t3 = bytes([20, 4, 0, 0, 0, 0, 0, 0, 0, 0]) + size + bytes(14)
    table = t1 + t2 + t3                # 84 bytes
    pix = [rgb565(f) for f in frames]
    offs, pos = b"", 0
    for p in pix:
        offs += le32(pos)
        pos += len(p)
    pixels = b"".join(pix)
    a = 368
    b = a + len(table)
    c = b + len(offs)
    d = c + len(pixels)
    return head + le32(a) + le32(b) + le32(c) + le32(d) + table + offs + pixels + b"\xfc\xff\x00\x00"


def build_writes(blob: bytes):
    """Return a list of blocks; each block is a list of BLE writes."""
    start = end = bytes([0x00, 0xFF, 0xFF, 0xFF])
    first = (b"\x88\x00\x00" + (len(blob) + 17).to_bytes(4, "big") + b"\x00"
             + bytes.fromhex("0805010009") + start + end + bytes.fromhex("0202FFFF") + blob[:218])
    blocks = []
    nblk = (len(blob) + BLOCK - 1) // BLOCK
    for bi in range(nblk):
        data = blob[bi * BLOCK:(bi + 1) * BLOCK]
        writes = []
        nchunk = (len(data) + CHUNK - 1) // CHUNK
        for ci in range(nchunk):
            if bi == 0 and ci == 0:
                pkt = first
            else:
                off = ci * CHUNK - (25 if bi == 0 else 0)
                pkt = data[off:off + CHUNK]
            writes.append(pkt + bytes([xor(pkt)]))
        blocks.append(writes)
    return blocks


def dial_start_cmd(blob_len: int) -> bytes:
    p = (bytes([0x09, 0x03, 4, 0, 8, 0, 0, 0xFF, 0xFC]) + blob_len.to_bytes(4, "big")
         + bytes([5, 0, 20]) + b"\xff" * 20)
    return full_packet(p)


ERASE_CMD = full_packet(bytes([0x08, 0x03, 0x00, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF]))
STATUS_CMD = full_packet(bytes([0, 19, 0]))


class Link:
    def __init__(self, client):
        self.c = client
        self.q = asyncio.Queue()

    def on_notify(self, _, data):
        self.q.put_nowait(bytes(data))

    async def start(self):
        await self.c.start_notify(NOTIFY_CHAR, self.on_notify)

    async def cmd(self, pkt, want, timeout=8.0):
        """Send on the command characteristic, return first reply matching want(reply)."""
        while not self.q.empty():
            self.q.get_nowait()
        await self.c.write_gatt_char(CMD_CHAR, pkt, response=True)
        return await self.wait(want, timeout)

    async def wait(self, want, timeout):
        end = asyncio.get_event_loop().time() + timeout
        while True:
            left = end - asyncio.get_event_loop().time()
            if left <= 0:
                return None
            try:
                r = await asyncio.wait_for(self.q.get(), left)
            except asyncio.TimeoutError:
                return None
            if want(r):
                return r


async def find_device(address=None):
    from bleak import BleakScanner
    if address:
        return address
    d = await BleakScanner.discover(timeout=8, return_adv=True)
    for a, (dev, adv) in d.items():
        if SERVICE in (adv.service_uuids or []) or (dev.name or "") == NAME:
            return dev.address
    raise SystemExit("Screen not found. Is the keyboard on (and the phone app closed)?")


async def device_status(link):
    r = await link.cmd(STATUS_CMD, lambda r: len(r) == 14 and r[9] == 20)
    return None if r is None else r[13]


async def do_info(address):
    from bleak import BleakClient
    addr = await find_device(address)
    async with BleakClient(addr, timeout=20) as c:
        link = Link(c)
        await link.start()
        print("connected", addr, "mtu", c.mtu_size)
        print("status byte:", await device_status(link), "(3 = ready for upload)")


async def do_upload(path, speed, dry, address, log=print, progress=None):
    frames = load_frames(path)
    blob = build_image_blob(frames, speed)
    return await do_upload_blob(blob, dry, address, log, progress)


async def do_upload_blob(blob, dry, address=None, log=print, progress=None):
    blocks = build_writes(blob)
    log(f"{len(blob)} bytes, {len(blocks)} blocks, "
        f"{sum(len(b) for b in blocks)} writes")
    if dry:
        log("dry run: nothing sent")
        return True
    from bleak import BleakClient
    addr = await find_device(address)
    async with BleakClient(addr, timeout=20) as c:
        link = Link(c)
        await link.start()
        log(f"connected {addr}")
        st = await device_status(link)
        log(f"status {st}")
        r = await link.cmd(dial_start_cmd(len(blob)), lambda r: len(r) == 11 and r[8] == 9 and r[9] == 4)
        log(f"dial mode reply {r.hex() if r else None}")
        if r is None or r[10] in (1, 5):
            log("device refused (busy or invalid)")
            return False
        r = await link.cmd(ERASE_CMD, lambda r: len(r) == 11 and r[8] == 8 and r[9] == 4, timeout=30)
        log(f"erase reply {r.hex() if r else None}")
        if r is None or r[10] != 2:
            log("erase did not confirm; aborting")
            return False
        for _ in range(100):
            st = await device_status(link)
            if st == 3:
                break
            await asyncio.sleep(0.1)
        else:
            log("device never became ready; aborting")
            return False
        log("writing...")
        while not link.q.empty():
            link.q.get_nowait()
        for i, wr in enumerate(blocks):
            for pkt in wr:
                await c.write_gatt_char(DATA_CHAR, pkt, response=False)
                await asyncio.sleep(0.03)
            ack = await link.wait(lambda r: len(r) == 11 and r[8] == 8 and r[9] == 6, 10)
            if progress:
                progress((i + 1) / len(blocks))
            if ack is None:
                log(f"block {i + 1}/{len(blocks)}: no ack")
            elif ack[10] in (1, 6):
                log(f"block {i + 1}: device reported error {ack[10]}; stopping")
                return False
            await asyncio.sleep(0.04)
        log("done")
        return True


def gui():
    import tkinter as tk
    from tkinter import filedialog, ttk
    import threading
    root = tk.Tk()
    root.title("OpenZoom screen uploader (Bluetooth)")
    path = tk.StringVar()
    speed = tk.IntVar(value=5)
    tk.Label(root, text="Image or GIF (cropped to 320x172, max 9 frames)").pack(padx=10, pady=4)
    row = tk.Frame(root)
    row.pack(padx=10)
    tk.Entry(row, textvariable=path, width=50).pack(side="left")
    tk.Button(row, text="Browse", command=lambda: path.set(
        filedialog.askopenfilename(filetypes=[("Images", "*.gif *.png *.jpg *.jpeg *.bmp")]))).pack(side="left")
    tk.Scale(root, from_=1, to=10, orient="horizontal", label="GIF speed", variable=speed).pack(fill="x", padx=10)
    bar = ttk.Progressbar(root, maximum=1.0, length=400)
    bar.pack(padx=10, pady=4)
    box = tk.Text(root, height=10, width=64)
    box.pack(padx=10, pady=4)

    def log(m):
        root.after(0, lambda: (box.insert("end", str(m) + "\n"), box.see("end")))

    def run():
        try:
            asyncio.run(do_upload(path.get(), speed.get(), False, None, log,
                                  lambda f: root.after(0, lambda: bar.configure(value=f))))
        except Exception as e:  # show errors in the window
            log(f"error: {e!r}")

    tk.Button(root, text="Upload", command=lambda: threading.Thread(target=run, daemon=True).start()).pack(pady=6)
    root.mainloop()



def time_packet(t):
    """Date/time frame as sent by the phone app (seen on the wire, 2026-12-08): 04 01 <year BE> <month> <day> <hour> <minute> <second>."""
    return full_packet(bytes([4, 1]) + t.year.to_bytes(2, "big") + bytes([t.month, t.day, t.hour, t.minute, t.second]))


async def do_sync_time(address):
    import datetime
    from bleak import BleakClient
    addr = await find_device(address)
    async with BleakClient(addr, timeout=20) as c:
        link = Link(c)
        await link.start()
        r = await link.cmd(time_packet(datetime.datetime.now()), lambda r: True, timeout=4)
        print("time sent, reply:", None if r is None else r.hex())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    sub.add_parser("gui")
    t = sub.add_parser("sync-time")
    t.add_argument("--address")
    i = sub.add_parser("info")
    i.add_argument("--address")
    u = sub.add_parser("upload")
    u.add_argument("file")
    u.add_argument("--speed", type=int, default=5)
    u.add_argument("--dry-run", action="store_true")
    u.add_argument("--address")
    a = ap.parse_args()
    if a.cmd == "scan":
        print(asyncio.run(find_device(None)))
    elif a.cmd == "info":
        asyncio.run(do_info(a.address))
    elif a.cmd == "sync-time":
        asyncio.run(do_sync_time(a.address))
    elif a.cmd == "gui":
        gui()
    else:
        ok = asyncio.run(do_upload(a.file, max(1, min(10, a.speed)), a.dry_run, a.address))
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
