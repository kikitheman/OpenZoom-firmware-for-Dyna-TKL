"""Pure protocol helpers (no I/O, no bleak, no PIL). Copied from tools/zoom_ble_upload.py.

Protocol notes: docs/lcd.md. Never add OTA/reset/factory commands here.
"""

SERVICE = "1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa"
CMD_CHAR = "1f400001-aab4-14a3-f1ba-f61f35cddbaa"     # commands (write)
NOTIFY_CHAR = "1f400002-aab4-14a3-f1ba-f61f35cddbaa"  # replies (notify)
DATA_CHAR = "1f400003-aab4-14a3-f1ba-f61f35cddbaa"    # bulk image data (write)
NAME = "ZOOM TKL DYNA"

WIDTH, HEIGHT = 320, 172
MAX_FRAMES = 9
BLOCK = 4096
CHUNK = 243


def xor(b) -> int:
    x = 0
    for v in b:
        x ^= v
    return x


def le32(v: int) -> bytes:
    return v.to_bytes(4, "little")


def full_packet(payload: bytes) -> bytes:
    """88 00 00 | len(4,BE) | xor | payload"""
    return b"\x88\x00\x00" + len(payload).to_bytes(4, "big") + bytes([xor(payload)]) + payload


def time_cmd(dt) -> bytes:
    """Screen module BLE date/time command, as the phone app sends it (observed on the wire):
    04 01 <year BE> <month> <day> <hour> <minute> <second>, local time, inside the usual 88 00 00 frame."""
    if not 1970 <= dt.year <= 65535:
        raise ValueError("year out of range")
    return full_packet(bytes([4, 1]) + dt.year.to_bytes(2, "big") + bytes([dt.month, dt.day, dt.hour, dt.minute, dt.second]))


def rgb565_from_rgb(rgb: bytes) -> bytes:
    """Convert packed RGB888 bytes to big-endian RGB565."""
    out = bytearray()
    for i in range(0, len(rgb) - 2, 3):
        v = ((rgb[i] >> 3) << 11) | ((rgb[i + 1] >> 2) << 5) | (rgb[i + 2] >> 3)
        out += bytes((v >> 8, v & 255))
    return bytes(out)


DELAY_MIN, DELAY_MAX = 1, 40   # device frame-delay byte range offered by this app
STOCK_DELAY_MAX = 10           # slowest value the phone app uses (its speed 1)
SPEED_LEVELS = DELAY_MAX       # UI "GIF speed" level 1..40 (40 = fastest)


def clamp_delay(delay: int) -> int:
    return max(DELAY_MIN, min(DELAY_MAX, int(delay)))


def speed_to_delay(level: int) -> int:
    """UI GIF speed level 1..40 (40 = fastest) -> device delay byte (41 - level, 1..40)."""
    return clamp_delay(DELAY_MAX + 1 - int(level))


def delay_to_speed(delay: int) -> int:
    return DELAY_MAX + 1 - clamp_delay(delay)


STOCK_SLOWEST_LEVEL = delay_to_speed(STOCK_DELAY_MAX)  # 31


def build_image_blob(rgb565_frames, delay: int, slot: int = 2) -> bytes:
    """rgb565_frames: list of bytes, each WIDTH*HEIGHT*2; delay = device frame-delay byte (1..40).
    Unit of the byte is unmeasured; assumed lower = faster."""
    n = len(rgb565_frames)
    # EXPERIMENTAL slot rule (hypothesis, not verified): the table entry that carries the
    # frames has id 3 (known to work; the keyboard's 2nd GIF slot). Slot 1 = swap ids 3 and 4.
    if slot not in (1, 2):
        raise ValueError("slot must be 1 or 2")
    frames_id, other_id = (3, 4) if slot == 2 else (4, 3)
    head = bytearray(28)
    head[0:12] = bytes([0, 0x44, 0x4C, 0x58, 0xFC, 0xFF, 0, 0, 0x60, 0x01, 3, 0])
    head[12] = n
    head[15] = 1
    head = bytes(head) + b"\xff" * 324  # 352 bytes
    size = bytes([1, 0x40, 0, 0xAC])    # 320 x 172 big endian
    t1 = bytes([21, 1, 0, 0, 0, 0, 0, 1, 0, 0]) + size + bytes(14)
    t2 = bytes([20, frames_id, 0, 1, clamp_delay(delay), 0, 0, n, 0, 0]) + size + bytes(14)
    t3 = bytes([20, other_id, 0, 0, 0, 0, 0, 0, 0, 0]) + size + bytes(14)
    table = t1 + t2 + t3                # 84 bytes
    offs, pos = b"", 0
    for p in rgb565_frames:
        offs += le32(pos)
        pos += len(p)
    pixels = b"".join(rgb565_frames)
    a = 368
    b = a + len(table)
    c = b + len(offs)
    d = c + len(pixels)
    return head + le32(a) + le32(b) + le32(c) + le32(d) + table + offs + pixels + b"\xfc\xff\x00\x00"


def build_writes(blob: bytes):
    """Return a list of 4 KB blocks; each block is a list of BLE writes."""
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


def is_status_reply(r: bytes) -> bool:
    return len(r) == 14 and r[9] == 20


def is_dial_reply(r: bytes) -> bool:
    return len(r) == 11 and r[8] == 9 and r[9] == 4


def is_erase_reply(r: bytes) -> bool:
    return len(r) == 11 and r[8] == 8 and r[9] == 4


def is_block_ack(r: bytes) -> bool:
    return len(r) == 11 and r[8] == 8 and r[9] == 6
