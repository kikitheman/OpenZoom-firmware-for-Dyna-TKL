# SPDX-License-Identifier: GPL-3.0-or-later
"""Live parts over a film (format OZP1, docs/screen-parts.md, firmware/screen/app/parts.h): pictures that come and go with the time, Caps Lock, a
notification, the link or the weather. Here: writing the format, the checks the screen makes, and the page at rest for the preview."""
import struct
from dataclasses import dataclass, field

W, H, STRIPS, MAX, SHOWN, FULL = 320, 172, 80, 96, 72, 8
H1, H2, M1, M2, CAPS, COUNT, NEWS, LINK, BATTERY, SKY = range(10)          # triggers
SPREAD, BAKED, ONCE, FRAMES = 1, 2, 4, 8                                             # flags of a part
_MASK = 0x07E0F81F
HEAD = 48


@dataclass
class Part:
    trigger: int
    values: tuple                                   # for which values of the trigger it is there
    runs: dict = field(default_factory=dict)        # panel line (0 is x = 319) -> the words of its runs
    flags: int = 0
    curves: tuple = (0, 0)                          # when it comes, when it goes
    delay: tuple = (0, 0)
    middle: int = None                              # x where a spreading light begins, and what a part leans around
    step: int = 0                                   # ms a strip; with FRAMES ms a picture: runs is then a list of pictures, the last `going` of them
    going: int = 0                                  # show how it goes, the ones before how it comes (and stays)


def line(pixels):
    """The runs of a line. pixels: 172 times None (see-through), a colour (RGB565), or (colour, share): the colour is added to share of 32 of the ground."""
    out, y = [], 0
    while y < H:
        p = pixels[y]
        if p is None:
            y += 1
            continue
        a, solid = y, isinstance(p, int)
        while y < H and pixels[y] is not None and isinstance(pixels[y], int) == solid:
            y += 1
        some = pixels[a:y]
        if not solid:
            out.append(a | len(some) << 8 | 2 << 16)
            for c, share in some:
                assert 0 <= share <= 31
                out.append(((c | c << 16) & _MASK) << 5 | share)
        elif len(set(some)) == 1:
            out += [a | len(some) << 8 | 1 << 16, some[0]]
        else:
            out.append(a | len(some) << 8 | 3 << 16)
            some = some + [0]
            out += [some[i] | some[i + 1] << 16 for i in range(0, len(some) - 1, 2)]
    return out


def build(parts, curves, half=False):
    """curves: [(ms from one sample to the next, [(height in pixels, lean, level), ...])]; height: down is positive; lean: pixels up or down a pixel sideways."""
    if len(parts) > MAX:
        raise ValueError("at most %d parts" % MAX)
    baked = any(p.flags & BAKED for p in parts)
    out = bytearray(HEAD + 20 * len(parts) + 8 * len(curves))
    at, cu = HEAD, HEAD + 20 * len(parts)
    for i, (ms, some) in enumerate(curves):
        struct.pack_into("<IHH", out, cu + 8 * i, len(out), len(some), ms)
        for dy, lean, level in some:
            out += struct.pack("<hbB", max(-32768, min(32767, round(dy * 8))), max(-127, min(127, round(lean * 1024))), level)
    longest = [0] * 12
    for i, p in enumerate(parts):
        pics = p.runs if p.flags & FRAMES else [p.runs]
        if p.flags & FRAMES and not (0 <= p.going < len(pics) <= 255 and 1 <= p.step <= 255 and not p.flags & (SPREAD | BAKED)):
            raise ValueError("a sequence has 1 to 255 pictures, at least one of them for how it comes")
        lines = [k for pic in pics for k, r in pic.items() if r]
        s0, s1 = min(lines) // 4, max(lines) // 4 + 1
        middle = min(max((W - 1 - p.middle) // 4, s0), s1 - 1) if p.middle is not None else (s0 + s1) // 2
        far = 0 if p.flags & FRAMES else max(middle - s0, s1 - 1 - middle) * p.step
        for c, d, n in zip(p.curves, p.delay, (len(pics) - p.going, p.going)):
            longest[p.trigger] = max(longest[p.trigger], d + 20 + (n * p.step if p.flags & FRAMES else far + curves[c][0] * len(curves[c][1])))
        rows, table = bytearray(), []
        base = len(out) + 4 * (4 * (s1 - s0) * len(pics) + 1)
        for pic in pics:
            for k in range(4 * s0, 4 * s1):
                table.append(base + len(rows))
                rows += struct.pack("<%dI" % len(pic.get(k, ())), *pic.get(k, ()))
        table.append(base + len(rows))
        struct.pack_into("<BBHBBBBHHBBHI", out, at + 20 * i, p.trigger, p.flags, sum(1 << v for v in p.values), s0, s1, middle, p.step, p.delay[0], p.delay[1],
                         p.curves[0], p.curves[1], len(pics) - p.going | p.going << 8 if p.flags & FRAMES else W - 1 - p.middle if p.middle is not None else 0, len(out))
        out += struct.pack("<%dI" % len(table), *table) + rows
    struct.pack_into("<4sIHHIIHH12H", out, 0, b"OZP1", len(out), len(parts), len(curves), at, cu, max(longest), (1 if half else 0) | (2 if baked else 0), *longest)
    return bytes(out)


def length(data, at=0):
    """The bytes of the parts at data[at:], or 0 if they are not valid (pa_ok in the firmware)."""
    if at < 0 or len(data) - at < HEAD or data[at:at + 4] != b"OZP1":
        return 0
    size, n, nc, ps, cs, _, _ = struct.unpack_from("<IHHIIHH", data, at + 4)
    if size < HEAD or size > len(data) - at or n > MAX or not 1 <= nc <= 64 or (ps | cs | size) & 3 or ps > size or (size - ps) // 20 < n or cs > size or (size - cs) // 8 < nc:
        return 0
    for i in range(nc):
        o, k, ms = struct.unpack_from("<IHH", data, at + cs + 8 * i)
        if not k or not ms or o & 3 or o > size or (size - o) // 4 < k:
            return 0
    for i in range(n):
        t, flags, _, s0, s1, mid, step, _, _, c0, c1, many, d = struct.unpack_from("<BBHBBBBHHBBHI", data, at + ps + 20 * i)
        if t > SKY or s1 > STRIPS or not s0 <= mid < s1 or c0 >= nc or c1 >= nc or d & 3 or d > size:
            return 0
        come, go = (many & 255, many >> 8) if flags & FRAMES else (1, 0)
        rows = 4 * (s1 - s0) * (come + go) + 1
        if not come or come + go > 255 or flags & FRAMES and (not step or flags & (SPREAD | BAKED)) or (size - d) // 4 < rows:
            return 0
        o = struct.unpack_from("<%dI" % rows, data, at + d)
        if any(v & 3 or v > size for v in o) or any(a > b for a, b in zip(o, o[1:])):
            return 0
    return size


def values(state, half=False):
    """What each trigger is at, as pa_value in the firmware. state: screentheme.State."""
    out = [15] * 10
    if state.sod >= 0:
        m = state.sod // 60
        h, m = m // 60 % 24, m % 60
        if half:
            h = (h + 11) % 12 + 1
        out[:4] = 14 if half and h < 10 else h // 10, h % 10, m // 10, m % 10
    get = state.values.get
    out[CAPS] = state.leds >> 1 & 1
    out[COUNT] = 1 if (get(30) or 0) > 0 else 0
    out[NEWS] = 0
    out[LINK] = state.conn if 0 <= state.conn < 15 else 15
    out[BATTERY] = 2 if state.charge == 2 else 1 if not state.charge and 0 < state.battery <= 15 else 0
    sky = get(29) or 0
    out[SKY] = sky if 0 < sky < 15 else 0
    return out


def draw(picture, data, state):
    """The parts at rest over a picture (rows from the top left, RGB565) -> the same with them."""
    n, _, ps = struct.unpack_from("<HHI", data, 8)
    now, px, todo = values(state, data[22] & 1), list(picture), []
    for i in range(n):
        t, flags, mask, s0, s1, *_, many, d = struct.unpack_from("<BBHBBBBHHBBHI", data, ps + 20 * i)
        d += 16 * (s1 - s0) * ((many & 255) - 1) if flags & FRAMES else 0
        if mask >> now[t] & 1 and not flags & ONCE:
            todo.append((not flags & BAKED, i, s0, s1, d))
    for _, _, s0, s1, d in sorted(todo):
        offs = struct.unpack_from("<%dI" % (4 * (s1 - s0) + 1), data, d)
        for k in range(4 * (s1 - s0)):
            x, q, end = W - 1 - 4 * s0 - k, offs[k], offs[k + 1]
            while q + 4 <= end:
                h, = struct.unpack_from("<I", data, q)
                q += 4
                y, c, kind = h & 255, h >> 8 & 255, h >> 16
                words = 1 if kind == 1 else c if kind == 2 else (c + 1) // 2
                if not h or q + 4 * words > end or y + c > H:
                    break
                if kind == 2:
                    for j, v in enumerate(struct.unpack_from("<%dI" % c, data, q)):
                        u = px[(y + j) * W + x]
                        u = (((u | u << 16) & _MASK) * (v & 31) + (v & ~31)) >> 5 & _MASK
                        px[(y + j) * W + x] = (u | u >> 16) & 0xFFFF
                else:
                    ink = struct.unpack_from("<H", data, q) * c if kind == 1 else struct.unpack_from("<%dH" % c, data, q)
                    px[y * W + x:(y + c) * W + x:W] = ink
                q += 4 * words
    return px
