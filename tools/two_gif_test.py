#!/usr/bin/env python3
"""Experiment: one upload package holding TWO GIFs (record 3 and record 4).
Record 4 frame start is implied by order (hypothesis, unverified).
Usage: python tools/two_gif_test.py [--dry-run] [--a a.gif --b b.gif]
Without files it makes test GIFs: A = red with "A 1..3", B = blue with "B 1..3".
SPDX-License-Identifier: GPL-3.0-or-later"""
import argparse, asyncio, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import zoom_ble_upload as z


def test_frames(letter, color, n=4):
    from PIL import Image, ImageDraw
    out = []
    for i in range(n):
        im = Image.new("RGB", (z.WIDTH, z.HEIGHT), color)
        d = ImageDraw.Draw(im)
        d.text((140 + i * 4, 70), f"{letter}{i + 1}", fill=(255, 255, 255))
        d.rectangle((10 + i * 70, 10, 50 + i * 70, 40), fill=(255, 255, 255))
        out.append(im)
    return out


def build_two_blob(fa, fb, speed_a, speed_b, start_byte=None):
    n3, n4 = len(fa), len(fb)
    frames = fa + fb
    n = len(frames)
    head = bytearray(28)
    head[0:12] = bytes([0, 0x44, 0x4C, 0x58, 0xFC, 0xFF, 0, 0, 0x60, 0x01, 3, 0])
    head[12] = n
    head[15] = 1
    head = bytes(head) + b"\xff" * 324
    size = bytes([1, 0x40, 0, 0xAC])
    t1 = bytes([21, 1, 0, 0, 0, 0, 0, 1, 0, 0]) + size + bytes(14)
    t2 = bytes([20, 3, 0, 1, 11 - speed_a, 0, 0, n3, 0, 0]) + size + bytes(14)
    r3 = [20, 4, 0, 1, 11 - speed_b, 0, 0, n4, 0, 0]
    if start_byte is not None:  # experiment: record-4 first-frame index at this byte
        r3[start_byte] = n3
    t3 = bytes(r3) + size + bytes(14)
    table = t1 + t2 + t3
    pix = [z.rgb565(f) for f in frames]
    offs, pos = b"", 0
    for p in pix:
        offs += z.le32(pos)
        pos += len(p)
    pixels = b"".join(pix)
    a = 368; b = a + len(table); c = b + len(offs); d = c + len(pixels)
    return head + z.le32(a) + z.le32(b) + z.le32(c) + z.le32(d) + table + offs + pixels + b"\xfc\xff\x00\x00"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a"); ap.add_argument("--b")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--speed", type=int, default=5)
    ap.add_argument("--start-byte", type=int, help="record-4 byte index (8 or 9) that holds the first frame index")
    a = ap.parse_args()
    fa = z.load_frames(a.a)[:4] if a.a else test_frames("A", (200, 0, 0))
    fb = z.load_frames(a.b)[:4] if a.b else test_frames("B", (0, 0, 200))
    blob = build_two_blob(fa, fb, a.speed, a.speed, a.start_byte)
    # reuse the single-GIF uploader by monkeypatching the blob builder
    z.build_image_blob = lambda frames, speed: blob
    ok = await z.do_upload_blob(blob, a.dry_run) if hasattr(z, "do_upload_blob") else None
    return ok

if __name__ == "__main__":
    asyncio.run(main())
