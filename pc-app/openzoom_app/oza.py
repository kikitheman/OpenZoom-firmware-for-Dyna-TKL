"""OZA1: compressed animations for the OpenZoom screen firmware, and their upload over USB through the keyboard.

Format (docs/screen-animation-format.md): one shared palette of up to 256 RGB565 colours, a key frame (frame 0
complete) and one change list per frame. Entry j of the frame table turns frame j-1 into frame j (entry 0 turns
the last frame back into frame 0, so the loop needs no key frame). A change list walks the pixels left to right,
top to bottom:
    00-3F  skip 1-64 pixels (unchanged)
    40-7F  repeat the next colour index 1-64 times
    80-BF  1-64 colour indices follow
    C0/C1/C2 lo hi   the same three with a 16-bit count (1-65535)
    FF     end of frame (the rest is unchanged)

Upload (OpenZoom screen firmware only; ask with the info query 0xFB first, it answers "OZSCR"):
    0x60 begin   00 total(4)              erases the old animation's header, shows the upload page
    0x61 write   00 offset(4) data(1-448) offsets in order, multiples of 8; the same chunk twice is fine
    0x62 end     00 total(4) crc32(4)     CRC-32 (zlib) of the image without its first 4 bytes; then the
                                          screen writes the magic "OZA1" and plays the animation
    0x63 control 00 n                     n = 0 query (value = area size), 1 cancel, 2 delete the animation
Every command is answered with A5 cmd 00 06 FE status value(4): status 0 ok, 1 bad request, 2 wrong offset
(value = the offset expected), 3 flash failed, 4 checksum mismatch, 5 no upload in progress.
"""
import contextlib
import struct
import threading
import time
import zlib

from .protocol import WIDTH, HEIGHT
from .weather import crc16, screen_frame

MAGIC = b"OZA1"
HEADER_SIZE = 64
AREA = 0x2B0000            # bytes the screen keeps for the animation (0x400000..0x6B0000; themes follow)
MAX_IMAGE = AREA - 8
CHUNK = 448                # data bytes per write command (a multiple of 8)
MIN_SKIP = 8               # shorter unchanged stretches are sent again: a skip costs a new display window
PIXELS = WIDTH * HEIGHT

CMD_BEGIN, CMD_WRITE, CMD_END, CMD_CONTROL, CMD_SPEED, CMD_INFO = 0x60, 0x61, 0x62, 0x63, 0x64, 0xFB
STATUS_TEXT = {0: "ok", 1: "bad request", 2: "wrong offset", 3: "flash write failed", 4: "checksum mismatch",
               5: "no upload in progress"}


class OzaError(Exception):
    pass


class TooLarge(OzaError):
    def __init__(self, size: int, limit: int):
        super().__init__(f"The animation needs {size // 1024} KB after compression; the screen keeps "
                         f"{limit // 1024} KB. Use fewer frames or a shorter clip.")
        self.size, self.limit = size, limit


# ---------------------------------------------------------------- colours

def rgb565(r: int, g: int, b: int) -> int:
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def _palette_image(frames, colours: int = 256):
    """One palette for all frames: quantise a strip made from (at most 32) frames."""
    from PIL import Image
    step = max(1, len(frames) // 32)
    pick = frames[::step][:32]
    strip = Image.new("RGB", (WIDTH, HEIGHT * len(pick)))
    for i, f in enumerate(pick):
        strip.paste(f.convert("RGB"), (0, HEIGHT * i))
    return strip.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def _changed_mask(a, b, tolerance: int):
    """Mask (mode L, 255 = take a) of pixels whose largest channel difference to b is above tolerance."""
    from PIL import ImageChops
    r, g, bl = ImageChops.difference(a, b).split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    return worst.point(lambda v: 255 if v > tolerance else 0)


TOLERANCE_LADDER = (12, 24, 40, 56, 80, 120, 255)


def index_frames(frames, dither: bool = False, colours: int = 256, tolerance: int = 0, max_pixels=None):
    """PIL RGB frames (WIDTH x HEIGHT) -> (palette as RGB565 list, list of index bytes per frame).
    tolerance > 0: a pixel keeps what the screen already shows unless some channel changes by more than
    tolerance (0-255). The comparison is against the screen, not the previous source frame, so the error
    never grows above tolerance.
    max_pixels: per frame, the most pixels that may change (a list as long as frames, entry 0 unused). A frame that
    changes more leaves out larger and larger colour changes, only for that frame, until it fits; quiet frames
    stay as sharp as tolerance allows."""
    from PIL import Image
    if not frames:
        raise OzaError("No frames.")
    for f in frames:
        if f.size != (WIDTH, HEIGHT):
            raise OzaError(f"Frames must be {WIDTH} x {HEIGHT}.")
    pal_img = _palette_image(frames, colours)
    dmode = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    quant = [f.convert("RGB").quantize(palette=pal_img, dither=dmode) for f in frames]
    if tolerance <= 0 and max_pixels is None:
        indexed = [q.tobytes() for q in quant]
    else:
        shown = quant[0].convert("RGB")
        indexed = [quant[0].tobytes()]
        for j, q in enumerate(quant[1:], 1):
            rgb = q.convert("RGB")
            ladder = [tolerance] + [t for t in TOLERANCE_LADDER if t > tolerance]
            for tol in ladder:
                mask = _changed_mask(rgb, shown, tol)
                if max_pixels is None or tol == ladder[-1] or mask.histogram()[255] <= max_pixels[j]:
                    break
            shown = Image.composite(rgb, shown, mask)
            indexed.append(shown.quantize(palette=pal_img, dither=Image.Dither.NONE).tobytes())
    raw = pal_img.getpalette()[:768]
    used = max(max(ix) for ix in indexed) + 1
    pal = [rgb565(raw[3 * i], raw[3 * i + 1], raw[3 * i + 2]) for i in range(used)]
    return pal, indexed


# ---------------------------------------------------------------- change lists

def _put(out: bytearray, kind: int, n: int, data: bytes = b"", colour: int = 0):
    """kind 0 skip, 1 repeat, 2 literal."""
    while n:
        k = min(n, 0xFFFF)
        if k <= 64:
            out.append(kind << 6 | (k - 1))
        else:
            out += bytes((0xC0 | kind, k & 0xFF, k >> 8))
        if kind == 1:
            out.append(colour)
        elif kind == 2:
            out += data[:k]
            data = data[k:]
        n -= k


def _put_pixels(out: bytearray, seg: bytes):
    """Changed pixels: runs of 3 or more as repeats, the rest as literals."""
    n, k, lit = len(seg), 0, 0
    while k < n:
        r = k + 1
        c = seg[k]
        while r < n and seg[r] == c:
            r += 1
        if r - k >= 3:
            if lit < k:
                _put(out, 2, k - lit, seg[lit:k])
            _put(out, 1, r - k, colour=c)
            lit = r
        k = r
    if lit < n:
        _put(out, 2, n - lit, seg[lit:n])


def encode_frame(cur: bytes, prev: bytes = None) -> bytes:
    """Change list turning prev into cur (prev None: the whole frame)."""
    n = len(cur)
    out = bytearray()
    if prev is None:
        _put_pixels(out, cur)
        out.append(0xFF)
        return bytes(out)
    i = 0
    while i < n:
        j = i
        while j + 64 <= n and cur[j:j + 64] == prev[j:j + 64]:
            j += 64                     # whole unchanged blocks at C speed
        while j < n and cur[j] == prev[j]:
            j += 1
        if j == n:
            break                       # the rest is unchanged: end of frame
        if j - i >= MIN_SKIP:
            _put(out, 0, j - i)         # long unchanged stretch: skip it
            i = j
        # changed stretch from i (a short unchanged start is sent again), over short unchanged gaps
        k = j
        while k < n:
            if cur[k] != prev[k]:
                k += 1
                continue
            g = k
            while g < n and cur[g] == prev[g]:
                g += 1
            if g == n or g - k >= MIN_SKIP:
                break
            k = g
        _put_pixels(out, cur[i:k])
        i = k
    out.append(0xFF)
    return bytes(out)


def decode_frame(code: bytes, screen: bytearray) -> int:
    """Reference decoder (mirrors the screen firmware): applies a change list to screen (index per pixel).
    Returns the number of code bytes used."""
    p, pos, end = 0, 0, len(code)
    while p < end:
        c = code[p]
        p += 1
        if c == 0xFF:
            break
        if c < 0xC0:
            kind, n = c >> 6, (c & 0x3F) + 1
        elif c <= 0xC2:
            kind, n = c & 3, code[p] | code[p + 1] << 8
            p += 2
        else:
            raise OzaError("bad code %02x" % c)
        if kind == 0:
            pos += n
        elif kind == 1:
            screen[pos:pos + n] = bytes([code[p]]) * n
            p += 1
            pos += n
        else:
            screen[pos:pos + n] = code[p:p + n]
            p += n
            pos += n
        if pos > PIXELS:
            raise OzaError("frame runs past the screen")
    return p


# ---------------------------------------------------------------- image

def build(frames, delays_ms, dither: bool = False, colours: int = 256, tolerance: int = 0,
          limit: int = MAX_IMAGE, speed: float = 0.0) -> bytes:
    """PIL RGB frames + per-frame delays (ms) -> OZA1 image (with its magic). Raises OzaError if larger than limit.
    speed > 0: every frame may change only as many pixels as the screen can draw in that share of the previous
    frame's delay (see index_frames max_pixels); 0.7 is a good value."""
    if len(frames) != len(delays_ms):
        raise OzaError("One delay per frame.")
    if len(frames) > 0xFFFF:
        raise OzaError("Too many frames.")
    max_pixels = None
    if speed > 0:
        max_pixels = [0] + [int(speed * d * 1000 / COST_PIXEL_US) for d in delays_ms[:-1]]
    pal, idx = index_frames(frames, dither, colours, tolerance, max_pixels)
    n = len(idx)
    key = encode_frame(idx[0])
    codes = [encode_frame(idx[j], idx[j - 1]) for j in range(1, n)]
    codes.insert(0, encode_frame(idx[0], idx[-1]) if n > 1 else b"\xff")
    pal_off = HEADER_SIZE
    table_off = pal_off + 2 * len(pal)
    table_off += (-table_off) % 8
    key_off = table_off + 8 * n
    body = bytearray()
    offsets = []
    pos = key_off + len(key)
    for c in codes:
        offsets.append(pos)
        pos += len(c)
    total = pos
    if total > limit:
        raise TooLarge(total, limit)
    body += struct.pack("<%dH" % len(pal), *pal)
    body += b"\x00" * (table_off - pal_off - 2 * len(pal))
    for off, d in zip(offsets, delays_ms):
        body += struct.pack("<IHH", off, max(10, min(0xFFFF, int(round(d)))), 0)
    body += key
    for c in codes:
        body += c
    crc = zlib.crc32(bytes(body))
    header = MAGIC + struct.pack("<HHHHHHIIIII", HEADER_SIZE, WIDTH, HEIGHT, n, len(pal), 0, total, crc,
                                 pal_off, table_off, key_off)
    header += b"\x00" * (HEADER_SIZE - len(header))
    img = header + bytes(body)
    assert len(img) == total
    return img


def every_nth(frames, delays_ms, step: int):
    """Keep every step-th frame; each kept frame stays on for the frames it replaces (same total length)."""
    keep = list(range(0, len(frames), step))
    ends = keep[1:] + [len(frames)]
    return [frames[a] for a in keep], [sum(delays_ms[a:b]) for a, b in zip(keep, ends)]


# Gentlest first: (colours, tolerance). Frame skipping comes after the last of these.
FIT_LEVELS = ((256, 0), (256, 12), (128, 24), (64, 40))

# What drawing costs on the screen (screen firmware v5, measured on the owner's keyboard on 2026-12-14 with two 40-frame
# clips: 741 windows + 31675 pixels per frame took 69.5 ms, 59 windows + 43236 pixels took 81.0 ms; whole-screen redraw
# 102 ms). The pixels dominate; opening a display window is almost free.
COST_PIXEL_US = 1.85
COST_WINDOW_US = 14.0
SMOOTH_AVG = 0.9          # the average draw time may use this much of the average frame delay ...
SMOOTH_LATE = 0.08        # ... and at most this share of the frames may take longer than 1.15 times their delay


def entry_cost_ms(img: bytes, offset: int, pixel_us: float = COST_PIXEL_US, window_us: float = COST_WINDOW_US) -> float:
    """Estimated time the screen needs to draw the change list at offset (same windows as the screen firmware opens)."""
    p, pos, open_end, windows, pixels = offset, 0, None, 0, 0
    area = WIDTH * HEIGHT
    while True:
        c = img[p]
        p += 1
        if c == 0xFF:
            break
        if c < 0xC0:
            op, n = c >> 6, (c & 63) + 1
        else:
            op, n = c & 3, img[p] | img[p + 1] << 8
            p += 2
        if op == 0:
            open_end = None
            pos += n
            continue
        p += 1 if op == 1 else n
        while n and pos < area:
            if open_end is None:
                x = pos % WIDTH
                open_end = pos + (WIDTH - x) if x else area
                windows += 1
            k = min(n, open_end - pos)
            pos += k
            n -= k
            pixels += k
            if pos == open_end:
                open_end = None
    return (pixels * pixel_us + windows * window_us) / 1000.0


def play_cost(img: bytes, pixel_us: float = COST_PIXEL_US, window_us: float = COST_WINDOW_US):
    """-> (average draw time ms, share of frames that take longer than 1.15 times their delay, average delay ms) over
    the change lists the screen draws while looping (entries 1 to n-1; the key frame is drawn once)."""
    info = parse(img)
    n = info["frames"]
    if n < 2:
        return 0.0, 0.0, 0.0
    costs = [entry_cost_ms(img, info["table"][j][0], pixel_us, window_us) for j in range(1, n)]
    delays = [info["table"][j][1] for j in range(1, n)]
    late = sum(1 for c, d in zip(costs, delays) if c > 1.15 * d)
    return sum(costs) / len(costs), late / len(costs), sum(delays) / len(delays)


def plays_smoothly(img: bytes) -> bool:
    avg, late, delay = play_cost(img)
    return avg <= SMOOTH_AVG * delay and late <= SMOOTH_LATE


# Stronger first: how much a small colour change may be left out so that less has to be drawn.
SMOOTH_LEVELS = FIT_LEVELS + ((64, 56), (64, 80))


def build_fit(frames, delays_ms, limit: int = MAX_IMAGE, log=print, smooth: bool = True):
    """Like build, but if the animation does not fit, lose detail step by step until it does:
    colour tolerance, fewer colours, then fewer frames (played for as long as before).
    smooth=True also wants the screen to be able to draw it in time (about 540 pixels a millisecond): a clip that
    changes too many pixels per frame loses detail, then frames, until it plays at its own speed.
    Returns (image, description of what was given up)."""
    size = None
    levels = SMOOTH_LEVELS if smooth else FIT_LEVELS
    for colours, tol in levels:
        try:
            img = build(frames, delays_ms, colours=colours, tolerance=tol, limit=limit)
        except TooLarge as e:
            size = e.size
            log(f"{len(frames)} frames, {colours} colours, tolerance {tol}: {size // 1024} KB, too large")
            continue
        if smooth and len(frames) > 1 and not plays_smoothly(img):
            avg, late, delay = play_cost(img)
            log(f"{len(frames)} frames, {colours} colours, tolerance {tol}: the screen needs {avg:.0f} ms a frame, "
                f"{delay:.0f} ms asked for")
            for speed in (0.7, 0.5):
                try:
                    img = build(frames, delays_ms, colours=colours, tolerance=tol, limit=limit, speed=speed)
                except TooLarge:
                    continue
                if plays_smoothly(img):
                    avg, late, delay = play_cost(img)
                    log(f"busy frames given less detail: the screen needs {avg:.0f} ms a frame")
                    return img, _describe(colours, tol, 1, True)
            continue
        return img, _describe(colours, tol, 1)
    colours, tol = levels[-1]
    step = 2
    if size is not None:
        step = max(2, -(-size * 21 // (limit * 20)))     # a first guess from the last size, 5 % margin
    while True:
        f2, d2 = every_nth(frames, delays_ms, step)
        try:
            img = build(f2, d2, colours=colours, tolerance=tol, limit=limit)
        except TooLarge as e:
            log(f"every {step}th frame ({len(f2)} frames): {e.size // 1024} KB, too large")
            if len(f2) == 1:
                raise
            step += 1
            continue
        if smooth and len(f2) > 1 and not plays_smoothly(img):
            avg, late, delay = play_cost(img)
            log(f"every {step}th frame: the screen needs {avg:.0f} ms a frame, {delay:.0f} ms asked for")
            if len(f2) == 2:
                return img, _describe(colours, tol, step)
            step += 1
            continue
        return img, _describe(colours, tol, step)


def _describe(colours: int, tol: int, step: int, busy: bool = False) -> str:
    if (colours, tol, step, busy) == (256, 0, 1, False):
        return "lossless"
    parts = []
    if busy:
        parts.append("busy frames given less detail so the screen keeps up")
    if colours < 256:
        parts.append(f"{colours} colours")
    if tol:
        parts.append(f"small colour changes up to {tol} left out")
    if step > 1:
        parts.append(f"every {step}th frame kept (each shown longer, same length)")
    return ", ".join(parts)


def parse(img: bytes):
    """-> dict with palette, delays, key frame and change lists; checks what the screen firmware checks."""
    if img[:4] not in (MAGIC, b"\xff\xff\xff\xff"):
        raise OzaError("not an OZA1 image")
    hs, w, h, n, colours, _, total, crc, pal_off, table_off, key_off = struct.unpack_from("<HHHHHHIIIII", img, 4)
    if hs != HEADER_SIZE or (w, h) != (WIDTH, HEIGHT) or not n or not 1 <= colours <= 256 or total != len(img):
        raise OzaError("bad header")
    if zlib.crc32(img[HEADER_SIZE:]) != crc:
        raise OzaError("bad checksum")
    pal = struct.unpack_from("<%dH" % colours, img, pal_off)
    table = [struct.unpack_from("<IHH", img, table_off + 8 * i)[:2] for i in range(n)]
    return {"palette": pal, "frames": n, "key": key_off, "table": table, "total": total}


def play(img: bytes, loops: int = 1):
    """Reference playback: yields the screen (index bytes) after the key frame and after every change list."""
    info = parse(img)
    screen = bytearray(PIXELS)
    decode_frame(img[info["key"]:], screen)
    yield bytes(screen)
    n = info["frames"]
    for step in range(1, loops * n + 1):
        j = step % n
        decode_frame(img[info["table"][j][0]:], screen)
        yield bytes(screen)


# ---------------------------------------------------------------- upload over USB (keyboard Raw HID 0x1C)

def fragments(frame: bytes):
    """A5 frame -> 32-byte 0x1C reports of up to 24 bytes each (type 2, bit 7 = more follow)."""
    out = []
    for off in range(0, len(frame), 24):
        part = frame[off:off + 24]
        r = bytearray(32)
        r[0] = 0x1C
        r[1] = 2 | (0x80 if off + 24 < len(frame) else 0)
        r[2], r[3], r[5] = off & 0xFF, off >> 8, len(part)
        r[8:8 + len(part)] = part
        c = crc16(bytes(r))
        r[6], r[7] = c & 0xFF, c >> 8
        out.append(bytes(r))
    return out


class Cancelled(Exception):
    pass


class WriteFailed(OzaError):
    """The screen's flash did not hold what was written: it ends the upload. Seen about once in 2 to 3 MB; a new upload erases and starts over."""


class LinkTrouble(OzaError):
    """A report got lost between this PC and the keyboard (another program on the same cable, for one): worth another try."""


class UsbLink:
    """Sends A5 frames to the screen through the keyboard and waits for the screen's answers, which the keyboard
    passes back in 0x1C reports after host traffic. Reports go out back to back; their ACKs are collected after."""

    def __init__(self, transport):
        self.t = transport
        self.rx = bytearray()
        self.replies = []

    def _take(self, r: bytes) -> bool:
        """A screen frame passed back by the keyboard: collect it. Returns False for anything else."""
        if len(r) < 8 or r[0] != 0x1C or r[5] == 0 or r[5] > 24:
            return False
        off = r[2] | r[3] << 8
        if off == 0:
            self.rx = bytearray()
        if off == len(self.rx):
            self.rx += r[8:8 + r[5]]
        if not r[1] & 0x80:
            if len(self.rx) >= 5 and self.rx[0] == 0xA5:
                self.replies.append(bytes(self.rx))
            self.rx = bytearray()
        return True

    def _acks(self, count: int):
        """Read count ACKs (collecting screen frames meanwhile). -> list of True/False in order."""
        out = []
        while len(out) < count:
            r = self.t.read(0.5)
            if r is None:
                raise LinkTrouble("The keyboard did not answer.")
            if not r:
                raise OzaError("Read from the keyboard failed (was it unplugged?).")
            if self._take(r):
                continue
            if len(r) >= 6 and r[0] == 0x1C and r[5] == 0:
                out.append((r[1] & 0x3F) == 1)
        return out

    def _write_all(self, reports):
        for rep in reports:
            if not self.t.write(rep):
                raise OzaError("Write to the keyboard failed (was it unplugged?).")
        return self._acks(len(reports))

    def settle(self, quiet: float = 0.15, most: float = 1.5):
        """Forget half answers and late ACKs: read until the keyboard has been quiet for a moment."""
        end = time.monotonic() + most
        while time.monotonic() < end and self.t.read(quiet):
            pass
        self.rx = bytearray()
        self.replies.clear()

    def preload(self, frame: bytes):
        """Send every fragment but the last: the keyboard keeps them until the last one arrives."""
        reps = fragments(frame)
        for _ in range(3):
            if all(self._write_all(reps[:-1])):
                return
        raise LinkTrouble("The keyboard did not take the data.")

    def finish(self, frame: bytes, tries: int = 50) -> bool:
        """Send the last fragment; the keyboard then passes the whole frame to the screen. It refuses while its
        queue to the screen is still full: try again shortly. -> False if it never took it."""
        last = fragments(frame)[-1]
        for _ in range(tries):
            if self._write_all([last])[0]:
                return True
            time.sleep(0.005)
        return False

    def send(self, frame: bytes):
        """Pass a frame to the keyboard; if the keyboard refuses the last fragment, send the whole frame again."""
        _give_way()
        for _ in range(4):
            if len(fragments(frame)) > 1:
                self.preload(frame)
            if self.finish(frame, tries=20):
                return
        raise LinkTrouble("The keyboard did not take the data.")

    def wait(self, cmd: int, timeout: float = 1.2, accept=None):
        """-> payload of the next answer to cmd (that accept(payload) likes), or None after timeout."""
        deadline = time.monotonic() + timeout
        while True:
            while self.replies:
                f = self.replies.pop(0)
                n = f[2] << 8 | f[3]
                if f[1] == cmd and len(f) >= 5 + n and (accept is None or accept(f[4:4 + n])):
                    return f[4:4 + n]
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            r = self.t.read(min(left, 0.3))
            if r:
                self._take(r)

    def request(self, cmd: int, payload: bytes, timeout: float = 1.2):
        """-> the screen's answer payload for cmd, or None."""
        self.replies.clear()
        self.send(screen_frame(cmd, payload))
        return self.wait(cmd, timeout)


def is_openzoom_screen(link: UsbLink) -> bool:
    a = link.request(CMD_INFO, b"\x00", timeout=0.8)
    return bool(a) and len(a) >= 7 and a[2:7] == b"OZSCR"


def _status(a):
    return (a[1], struct.unpack_from("<I", a, 2)[0]) if a and len(a) >= 6 and a[0] == 0xFE else None


def _command(link: UsbLink, cmd: int, payload: bytes, timeout: float = 1.2, tries: int = 4):
    for n in range(tries):
        try:
            st = _status(link.request(cmd, b"\x00" + payload, timeout))
        except LinkTrouble:
            if n == tries - 1:
                raise
            link.settle()
            continue
        if st:
            if cmd == CMD_END and n and st[0] == 5:      # no upload open any more: the first try did arrive, its answer was lost
                raise OzaError("The screen's last answer was lost. If it shows the new picture, all is well; if not, send it again.")
            return st
    raise OzaError("The screen did not answer (command %02x)." % cmd)


# Link speeds for command 0x64 (index: baud). The keyboard marks the frame (third payload byte A5) when it can
# follow; the screen switches only then, after its answer. Both go back to 115200 after 3 s without upload commands.
SPEEDS = {0: 115200, 1: 460800, 2: 921600}


def set_speed(link: UsbLink, index: int, log=print) -> bool:
    a = _status(link.request(CMD_SPEED, bytes((0, index, 0)), timeout=0.8))
    if a and a[0] == 0:
        time.sleep(0.01)
        ok = _status(link.request(CMD_CONTROL, b"\x00\x00", timeout=0.8))   # check the line at the new speed
        if ok and ok[0] == 0:
            log(f"Link to the screen: {SPEEDS[index]} baud")
            return True
        log(f"Link at {SPEEDS[index]} baud does not work; waiting for both ends to go back to 115200")
        time.sleep(3.5)
    return False


MAX_THEME = 0x940000 - 8         # screens with firmware from before 2026-12-25 keep 2 MB: theme_area() asks
MAX_FIRMWARE = 0x200000 - 8      # target 2: a new screen firmware (fwup.py)


def play_stats(link: UsbLink):
    """-> (frames drawn, frames slower than their delay, average ms, worst ms) since the animation started, or
    None if the screen firmware does not measure it (before v5)."""
    s1 = _status(link.request(CMD_CONTROL, b"\x00\x05", timeout=0.8))
    s2 = _status(link.request(CMD_CONTROL, b"\x00\x06", timeout=0.8))
    if not s1 or not s2 or s1[0] or s2[0]:
        return None
    return s2[1] & 0xFFFF, s2[1] >> 16, (s1[1] & 0xFFFF) / 10, (s1[1] >> 16) / 10


def theme_area(link: UsbLink):
    """-> the screen's theme area size in bytes, or None if its firmware has no themes (before v5)."""
    st = _status(link.request(CMD_CONTROL, b"\x00\x04", timeout=0.8))
    return st[1] if st and st[0] == 0 else None


def delete_theme(link: UsbLink) -> bool:
    st = _command(link, CMD_CONTROL, b"\x03", timeout=2.0)
    return st[0] == 0


CMD_BRIGHT = 0x77
BRIGHT_MIN = 5          # the screen firmware raises anything lower to this: never fully black (use the power command for that)


def clamp_brightness(percent) -> int:
    return max(BRIGHT_MIN, min(100, int(round(percent))))


def brightness_frame(percent) -> bytes:
    """The backlight brightness frame (0x77, `00 percent`). Fire and forget on the screen side, like 0x70 and 0x71."""
    return screen_frame(CMD_BRIGHT, bytes((0, clamp_brightness(percent))))


def set_brightness(link: UsbLink, percent) -> int:
    """Set the screen's backlight brightness (percent, 5 to 100). -> the value sent. The screen does not answer a
    set; use get_brightness to read it back. Needs the OpenZoom screen firmware with command 0x77."""
    link.send(brightness_frame(percent))
    return clamp_brightness(percent)


def get_brightness(link: UsbLink):
    """-> the screen's current brightness in percent, or None if it did not answer (older screen firmware)."""
    st = _status(link.request(CMD_BRIGHT, b"\x00\xff", timeout=0.8))
    return st[1] if st and st[0] == 0 else None


# Display speed switches (command 0x78, docs/screen-speed.md): quad SPI for pixels, DMA for solid fills, the
# UART receive interrupt. The screen starts with all three on and does not keep a change across a restart.
CMD_FAST = 0x78
FAST_QUAD, FAST_DMA, FAST_IRQ = 1, 2, 4
FAST_ALL = FAST_QUAD | FAST_DMA | FAST_IRQ


def get_display_mode(link: UsbLink):
    """-> (mode bits, DMA give-ups, bytes the receive ring lost) or None (screen firmware without command 0x78)."""
    st = _status(link.request(CMD_FAST, b"\x00\xff", timeout=0.8))
    if not st or st[0]:
        return None
    return st[1] & 0xFF, (st[1] >> 8) & 0xFF, st[1] >> 16


def set_display_mode(link: UsbLink, mode: int):
    """Switch quad / DMA / receive interrupt (bits FAST_*) until the screen restarts. -> the mode now, or None."""
    if not 0 <= mode <= FAST_ALL:
        raise ValueError("mode 0 to 7")
    st = _status(link.request(CMD_FAST, bytes((0, mode)), timeout=0.8))
    return st[1] & 0xFF if st and st[0] == 0 else None


def draw_times(link: UsbLink):
    """-> (last, slowest) full theme-page draw in ms since the mode was last set, or None."""
    st = _status(link.request(CMD_FAST, b"\x00\xfe", timeout=0.8))
    if not st or st[0]:
        return None
    return (st[1] & 0xFFFF) / 10, (st[1] >> 16) / 10


SELFTEST_STOP, SELFTEST_RUN, SELFTEST_RESULT = 0xFB, 0xFC, 0xFD


def self_test(link: UsbLink, what: int = SELFTEST_RESULT):
    """The screen's RAM and 96 MHz self-test (docs/screen-ram-clock.md). SELFTEST_RUN runs it and, if all is right,
    leaves the CPU at 96 MHz until the screen restarts; SELFTEST_STOP goes back to 48 MHz; SELFTEST_RESULT only asks.
    -> dict, or None (no answer, refused during an upload, or a firmware without the test)."""
    st = _status(link.request(CMD_FAST, bytes((0, what)), timeout=2.0))
    if not st or st[0]:
        return None
    v = st[1]
    return {"ram_tested": bool(v & 1), "ram_ok": bool(v & 2), "clock_tested": bool(v & 4), "speed_ok": bool(v & 8),
            "flash_ok": bool(v & 16), "measured_mhz": (v >> 8) & 0xFF, "mhz": (v >> 16) & 0xFF, "bad_kb": v >> 24}


def self_test_text(r) -> str:
    if not r["ram_tested"]:
        lines = ["Self-test: not run since the screen started."]
    elif not r["ram_ok"]:
        lines = ["RAM 0x11005C00 to 0x1100C000: FAILED, first bad word in KB %d (0x%08X). Clock test skipped."
                 % (r["bad_kb"], 0x11005C00 + 1024 * r["bad_kb"])]
    else:
        lines = ["RAM 0x11005C00 to 0x1100C000 (25 KB): good"]
        if r["clock_tested"]:
            lines.append("96 MHz: measured %d MHz (%s), flash checksum %s"
                         % (r["measured_mhz"], "right" if r["speed_ok"] else "WRONG",
                            "right" if r["flash_ok"] else "WRONG"))
    lines.append("CPU now at %d MHz" % r["mhz"])
    return "\n".join(lines)


REST_TEST, REST_KEPT, REST_WORDS = 0xF7, 0xF6, 4096


def rest_ram(link: UsbLink, what: int = REST_KEPT):
    """The 16 KB of screen RAM the firmware does not use (0x11001000 to 0x11002FFF and 0x1100C000 to 0x1100DFFF).
    REST_TEST writes and reads patterns and leaves the last one there; REST_KEPT, any time later, checks that nothing
    wrote over it. -> None (no answer or not supported), 0 all right, or the address of the first bad word."""
    st = _status(link.request(CMD_FAST, bytes((0, what)), timeout=2.0))
    if not st or st[0]:
        return None
    i = st[1]
    return 0 if i >= REST_WORDS else (0x11001000 if i < 2048 else 0x1100A000) + 4 * i


CMD_COVER = 0x79
COVER_ASK, COVER_ACCEPT, COVER_REMOVE = 0xFA, 0xF9, 0xF8


def cover_sum(pixels: bytes) -> int:
    """Checksum of a cover (screenextras.cover_data), as the screen computes it over its RAM (screen.c cover_sum). Never 0."""
    s = 0
    for a, b in struct.iter_unpack(">HH", pixels):
        s = ((s << 1 | s >> 31) + (b << 16 | a)) & 0xFFFFFFFF
    return s or 1


def cover_frames(pixels: bytes) -> list:
    return [screen_frame(CMD_COVER, b"\0" + struct.pack(">H", o // 2) + pixels[o:o + CHUNK]) for o in range(0, len(pixels), CHUNK)]


def put_cover(link: UsbLink, cover, before=None) -> bool:
    """Makes `cover` = (sum, pixels) the album cover the screen keeps; (0, b"") removes it. Sends the pixels only if the
    screen has another one. before() then runs first and every few frames
    (FastLink.tick: a cover takes over 2 s and the fast link ends 3 s after its last keep-alive). -> False: this screen cannot keep a cover."""
    want, pixels = cover
    st = _status(link.request(CMD_FAST, bytes((0, COVER_ASK)), timeout=0.8))
    if not st or st[0]:
        return False
    if st[1] == want:
        return True
    if not want:
        return bool(link.request(CMD_FAST, bytes((0, COVER_REMOVE)), timeout=0.8))
    for _ in range(2):
        for i, f in enumerate(cover_frames(pixels)):
            if before and i % 6 == 0:
                before()
            link.send(f)
        st = _status(link.request(CMD_FAST, bytes((0, COVER_ACCEPT)) + struct.pack(">I", want), timeout=0.8))
        if st and st[0] == 0 and st[1] == want:
            return True
    raise OzaError("The album cover did not arrive whole; trying again.")


CMD_MEDIA_PAGE, CMD_NOTIF_PAGE = 0x7A, 0x7B


def page_sum(img: bytes) -> int:
    """What the screen answers for a page of ours in place (screen.c pc_page_command). Never 0."""
    s = 0
    for b in img:
        s = ((s << 1 | s >> 31) + b) & 0xFFFFFFFF
    return s or 1


def put_page(link: UsbLink, cmd: int, img: bytes):
    """Makes img (screentheme.now_playing_page, notifications_page) the screen's page for cmd, if it is not yet. -> True; False: the screen
    cannot keep one now; None: no answer (a screen firmware without the command)."""
    st = _status(link.request(cmd, b"\0", timeout=0.8))
    if not st:
        return None
    if st[0]:
        return False
    want = page_sum(img)
    for _ in range(3):
        if st and st[0] == 0 and st[1] == want:
            return True
        st = _status(link.request(cmd, b"\0" + img, timeout=0.8))
        if st and st[0] == 4:                             # it does not know something in it: a screen without the looks (looks.py)
            return False
    if st and st[0] == 0 and st[1] == want:
        return True
    raise OzaError("The screen did not take the page.")


CMD_NOTIF_READ = 0x7C


def put_notifications(link: UsbLink, pages, new=0, before=None):
    """Gives the screen the notifications to browse (screentheme.notification_pages: the images), if it does not have them.
    new: how many pages stand in front of those it had, so that who is reading stays at the same notification (less than 0: some went).
    before() runs every few pages (FastLink.tick). -> True; False: it cannot keep them; None: no answer (an older firmware)."""
    def ask(payload):
        return _status(link.request(CMD_NOTIF_READ, b"\0" + payload, timeout=0.8))
    sums, s = [], 0
    for img in pages:
        for b in img:
            s = ((s << 1 | s >> 31) + b) & 0xFFFFFFFF
        sums.append(s)
    st = ask(b"")
    if not st:
        return None
    if st[0]:
        return False
    if st[1] == s:
        return True
    for _ in range(3):
        for i, img in enumerate(pages):
            if before and i % 4 == 0:
                before()
            st = ask(bytes((i,)) + img)
            if st and st[0] == 4:                         # as put_page
                return False
            if st != (0, sums[i]):
                break
        else:
            if ask(bytes((0xFF, len(pages), max(-99, min(99, new)) & 0xFF)) + struct.pack(">I", s)) == (0, s):
                return True
    raise OzaError("The screen did not take the notifications.")


class FastLink:
    """Keeps the keyboard-to-screen link at 921600 baud while live data flows (both ends drop back to 115200 3 s
    after the last upload command, 0x60-0x64). tick(link) every frame: it switches once, then sends a harmless
    query (0x63 00 00) every KEEP_S seconds. If the screen does not answer at the fast speed, it leaves the link
    alone for BACKOFF_S (both ends are back at 115200 by then)."""
    KEEP_S, DROP_S, BACKOFF_S = 2.0, 2.5, 30.0

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.fast = False
        self.at = -1e9
        self.off_until = -1e9

    def reset(self):
        self.fast, self.at = False, -1e9

    def tick(self, link: UsbLink) -> bool:
        now = self.clock()
        if now < self.off_until or now - self.at < self.KEEP_S:
            return self.fast
        if self.fast and now - self.at > self.DROP_S:
            self.fast = False                          # too long since the last upload command: both ends dropped back
        self.at = now
        if self.fast:
            st = _status(link.request(CMD_CONTROL, b"\x00\x00", timeout=0.5))
            if not (st and st[0] == 0):
                self.fast, self.off_until = False, now + self.BACKOFF_S
            return self.fast
        a = _status(link.request(CMD_SPEED, bytes((0, 2, 0)), timeout=0.5))
        if a and a[0] == 0:
            time.sleep(0.01)
            ok = _status(link.request(CMD_CONTROL, b"\x00\x00", timeout=0.5))
            self.fast = bool(ok and ok[0] == 0)
        if not self.fast:
            self.off_until = now + self.BACKOFF_S
        return self.fast


_uploads, _upload_thread = threading.Lock(), None


class UploadFirst(OzaError):
    """An upload has priority; what was being sent is sent again later."""


def _give_way():
    if _upload_thread not in (None, threading.get_ident()):
        raise UploadFirst("Waiting: an upload to the screen goes first.")


UPLOAD_ACTIVE = threading.Event()   # set while an upload runs: the live value feed (screenfeed) and the spectrum wait


@contextlib.contextmanager
def exclusive_link():
    """The keyboard for this thread alone, for an upload, ahead of everything else: whoever is sending stops before its
    next frame (UsbLink.send raises UploadFirst there; a cover takes over 2 s) and tries again after the upload. Every program handle gets every answer of the keyboard, and it
    assembles one frame at a time, so frames of another sender (the spectrum: 20 a second) break an upload."""
    global _upload_thread
    from . import weather
    with _uploads:                       # one upload after the other
        _upload_thread = threading.get_ident()
        UPLOAD_ACTIVE.set()              # before the lock: its holder gives way, others stay away instead of queueing
        try:
            with weather._send_lock:
                yield
        finally:
            UPLOAD_ACTIVE.clear()
            _upload_thread = None


def upload(*args, **kwargs):
    """Upload an OZA1 image to the OpenZoom screen firmware (see _upload); marks UPLOAD_ACTIVE meanwhile."""
    if UPLOAD_ACTIVE.is_set():           # inside exclusive_link
        return _upload_tries(*args, **kwargs)
    UPLOAD_ACTIVE.set()
    try:
        return _upload_tries(*args, **kwargs)
    finally:
        UPLOAD_ACTIVE.clear()


UPLOAD_TRIES = 5


def _upload_tries(link, img, *args, **kwargs):
    for n in range(1, UPLOAD_TRIES + 1):
        try:
            return _upload(link, img, *args, **kwargs)
        except WriteFailed as e:
            if n == UPLOAD_TRIES:
                raise
            cancel = kwargs.get("cancel")
            if cancel is not None and cancel.is_set():
                raise Cancelled("Upload cancelled")
            kwargs.get("log", print)("%s. Starting over (try %d of %d)" % (e, n + 1, UPLOAD_TRIES))
            time.sleep(RESTART_WAIT)         # both ends go back to the slow link speed by themselves after 3 s
            link.settle()


RESTART_WAIT = 4.0


def _upload(link: UsbLink, img: bytes, progress=None, cancel: threading.Event = None, log=print, fast: bool = True,
            target: int = 0):
    """Upload an OZA1 image to the OpenZoom screen firmware. progress(fraction) is called after every chunk.
    While the screen writes one chunk, the next one is already passed to the keyboard (all but its last fragment)."""
    total = len(img)
    if total > {1: MAX_THEME, 2: MAX_FIRMWARE}.get(target, MAX_IMAGE):
        raise OzaError("The image is too large for the screen.")
    if target == 1:
        area = theme_area(link)
        if area is None:
            raise OzaError("The screen firmware does not support themes (it needs v5).")
        if total > area - 8:
            raise OzaError("This theme needs newer screen firmware: the screen keeps %d KB, the theme is %d KB." % (area // 1024, total // 1024))
    data = b"\xff\xff\xff\xff" + img[4:]          # the screen writes the magic last
    crc = zlib.crc32(img[4:])
    status, _ = _command(link, CMD_BEGIN, struct.pack("<I", total) + (bytes([target]) if target else b""), timeout=3.0)
    if status:
        raise OzaError("The screen refused the upload: " + STATUS_TEXT.get(status, str(status)))
    speed = 0
    if fast:
        for index in (2, 1):
            if set_speed(link, index, log):
                speed = index
                break
    log(f"Sending {total // 1024} KB to the screen")
    t0 = time.monotonic()

    def frame_at(o):
        return screen_frame(CMD_WRITE, b"\x00" + struct.pack("<I", o) + data[o:o + CHUNK])

    def size_at(o):
        return min(CHUNK, total - o)

    def exchange(c):
        """-> (offset after chunk c, the next chunk's frame, already with the keyboard, the screen's answer to chunk c)."""
        n = c + size_at(c)
        pre = frame_at(n) if n < total else None
        if pre is not None:
            link.preload(pre)                        # overlaps the screen's work on chunk c
        return n, pre, _status(link.wait(CMD_WRITE, 3.0, accept=lambda p: _status(p) is not None and (
            _status(p)[0] != 0 or _status(p)[1] == n)))

    expected, cur, misses, resend = 0, None, 0, False
    while True:
        if cancel is not None and cancel.is_set():
            _command(link, CMD_CONTROL, b"\x01")
            raise Cancelled("Upload cancelled")
        if cur is None and expected >= total:
            break
        try:
            if cur is None:
                link.replies.clear()
                link.send(frame_at(expected))
                cur = expected
                continue
            if resend:
                link.send(frame_at(cur))             # the same chunk again: answered without writing twice
                resend = False
            nxt, pre, a = exchange(cur)
        except LinkTrouble:
            misses += 1
            if misses > 6:
                raise
            link.settle()
            resend = cur is not None
            continue
        if a is None:
            misses += 1
            if misses > 6:
                raise OzaError("The screen stopped answering at %d of %d bytes." % (cur, total))
            if speed and misses >= 2:
                log("No answer at the fast link speed: going back to 115200")
                time.sleep(3.5)                      # both ends fall back by themselves
                speed = 0
            resend = True
            continue
        misses = 0
        status, value = a
        if status == 2 and value % 8 == 0 and value <= total:
            expected, cur = value, None              # resynchronise on the screen's position
            continue
        if status:
            raise (WriteFailed if status == 3 else OzaError)("Write at %d failed: %s" % (cur, STATUS_TEXT.get(status, str(status))))
        if progress:
            progress(value / total)
        if pre is not None:
            cur = nxt
            try:
                resend = not link.finish(pre, tries=20)     # the keyboard lost the preloaded part: send it all again
            except LinkTrouble:
                misses, resend = 1, True
                link.settle()
        else:
            expected, cur = value, None
    status, _ = _command(link, CMD_END, struct.pack("<II", total, crc), timeout=3.0)
    if speed:
        set_speed(link, 0, lambda m: None)
    if status:
        raise OzaError("The screen did not accept %s: " % {1: "the theme", 2: "the new version"}.get(target, "the animation") + STATUS_TEXT.get(status, str(status)))
    log("Upload finished in %.0f s (%.1f KB/s)" % (time.monotonic() - t0, total / 1024 / max(0.1, time.monotonic() - t0)))


# ---------------------------------------------------------------- command line

def main(argv=None):
    """python -m openzoom_app.oza FILE [--mode fill|fit|stretch] [--lossless] [--save OUT.oza] [--dry-run]
       python -m openzoom_app.oza --delete        (removes the stored animation)"""
    import argparse
    from .imaging import Source, MODES
    from . import hid as hidt
    ap = argparse.ArgumentParser(prog="python -m openzoom_app.oza",
                                 description="Compress a picture or GIF and upload it to the OpenZoom screen firmware.")
    ap.add_argument("file", nargs="?")
    ap.add_argument("--mode", choices=("fill", "fit", "stretch"), default="fill")
    ap.add_argument("--save", help="also write the compressed image to this file")
    ap.add_argument("--dry-run", action="store_true", help="compress only, do not upload")
    ap.add_argument("--lossless", action="store_true",
                    help="fail if the animation does not fit, instead of losing detail until it does")
    ap.add_argument("--delete", action="store_true", help="delete the stored animation")
    ap.add_argument("--stats", action="store_true",
                    help="how long the screen takes to draw the playing animation's frames (screen firmware v5)")
    ap.add_argument("--display-mode", type=int, metavar="N",
                    help="display speed switches until the screen restarts: 1 quad SPI + 2 DMA + 4 receive interrupt "
                         "(7 = all, the default; 0 = as before); -1 shows the current mode")
    ap.add_argument("--draw-times", action="store_true",
                    help="last and slowest full page draw since the display mode was set")
    ap.add_argument("--self-test", choices=("run", "show", "stop", "rest", "rest-kept"),
                    help="screen RAM and 96 MHz test: run it (the CPU stays at 96 MHz until the screen restarts if all "
                         "is right), show the last result, or stop (back to 48 MHz); rest: test the 16 KB of RAM not in use, rest-kept: later, is the pattern "
                         "still there? If the screen freezes: unplug it")
    a = ap.parse_args(argv)
    img = None
    if a.file:
        src = Source(a.file)
        mode = {"fill": MODES[0], "fit": MODES[1], "stretch": MODES[2]}[a.mode]
        t0 = time.monotonic()
        frames, delays = src.all_frames_for(mode), src.all_delays_ms()
        if a.lossless:
            img, how = build(frames, delays), "lossless"
        else:
            img, how = build_fit(frames, delays)
        raw = len(src.keep) * WIDTH * HEIGHT * 2
        print("%d frame(s), %d KB compressed (raw %d KB, %.1fx, %s) in %.1f s; the screen keeps %d KB" % (
            len(src.keep), len(img) // 1024, raw // 1024, raw / len(img), how, time.monotonic() - t0,
            MAX_IMAGE // 1024))
        if a.save:
            open(a.save, "wb").write(img)
    if a.dry_run or (img is None and not a.delete and not a.stats and a.display_mode is None and not a.draw_times
                     and not a.self_test):
        return 0
    path = hidt.find_raw_path()
    if not path:
        print("Keyboard not found (USB cable).")
        return 1
    t = hidt.Transport(path)
    try:
        link = UsbLink(t)
        if not is_openzoom_screen(link):
            print("The screen does not run the OpenZoom screen firmware.")
            return 1
        if a.display_mode is not None:
            if a.display_mode >= 0:
                m = set_display_mode(link, a.display_mode)
                if m is None:
                    print("This screen firmware has no display speed switches (command 0x78).")
                    return 1
            st = get_display_mode(link)
            if st is None:
                print("This screen firmware has no display speed switches (command 0x78).")
                return 1
            m, fails, lost = st
            print("Display mode %d: quad SPI %s, DMA fills %s, receive interrupt %s; DMA gave up %d time(s), "
                  "receive ring lost %d byte(s)" % (m, "on" if m & FAST_QUAD else "off", "on" if m & FAST_DMA else "off",
                                                    "on" if m & FAST_IRQ else "off", fails, lost))
            return 0
        if a.self_test in ("rest", "rest-kept"):
            bad = rest_ram(link, REST_TEST if a.self_test == "rest" else REST_KEPT)
            print("No result: this screen firmware does not have this test, or the screen stopped (then unplug its cable and plug it in again)."
                  if bad is None else "RAM 0x11001000 to 0x11002FFF and 0x1100C000 to 0x1100DFFF (16 KB): " +
                  ("FAILED at 0x%08X" % bad if bad else "good" if a.self_test == "rest" else "the pattern is still there, nothing else uses it"))
            return 0 if bad == 0 else 1
        if a.self_test:
            res = self_test(link, {"run": SELFTEST_RUN, "show": SELFTEST_RESULT, "stop": SELFTEST_STOP}[a.self_test])
            if res is None:
                print("No result: this screen firmware has no self-test, an upload is running, or the screen stopped "
                      "(then unplug its cable and plug it in again).")
                return 1
            print(self_test_text(res))
            good = res["ram_ok"] and res["speed_ok"] and res["flash_ok"]
            return 0 if a.self_test != "run" or good else 1
        if a.draw_times:
            d = draw_times(link)
            if d is None:
                print("This screen firmware does not time page draws (command 0x78).")
                return 1
            print("Full page draw: last %.1f ms, slowest %.1f ms (since the display mode was last set)" % d)
            return 0
        if a.stats:
            st = play_stats(link)
            if st is None:
                print("This screen firmware does not measure playback (v5 does).")
                return 1
            print("Frames drawn: %d, of them slower than their delay: %d\n"
                  "Draw time per frame: average %.1f ms, worst %.1f ms" % st)
            return 0
        if a.delete:
            status, _ = _command(link, CMD_CONTROL, b"\x02", timeout=2.0)
            print("deleted" if status == 0 else "failed: " + STATUS_TEXT.get(status, str(status)))
            return status
        last = [0]

        def prog(f):
            if int(f * 20) != last[0]:
                last[0] = int(f * 20)
                print("%3d %%" % (f * 100), flush=True)
        upload(link, img, prog)
        return 0
    finally:
        t.close()


if __name__ == "__main__":
    raise SystemExit(main())
