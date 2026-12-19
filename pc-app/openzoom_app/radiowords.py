"""The radio set-up words of the screen module's Bluetooth radio, taken from the user's OWN module at install time.

Why: the module's radio only works with a few register words that the module's maker put in its own firmware. They are the
maker's data, so they are not in this repository and not in our releases (our release image has an empty, all 0xFF block for them).
When the screen firmware is written to a module, the app reads what is on the module first anyway (to keep a backup of the module's
own firmware); this module then takes the words from that data and puts them into the image that is about to be written, in
memory only. The words go back onto the chip they came from and nowhere else: they are never printed, logged, saved in another
file, or sent anywhere.

Where the words come from (checked, in this order):
  1. our own firmware already on the module: a block at BLOCK_OFFSET with a magic and a CRC (that is how later updates keep them);
  2. the module maker's firmware: a table of 84 words at STOCK_TABLE_OFFSET, accepted ONLY if its SHA-256 is one of KNOWN_STOCK_TABLES
     (checksums, not data: they say which firmware versions we have verified). Another version is not guessed at: the radio stays off;
  3. the user's backups of the module (screenflash.save_backup), for a module whose maker's firmware was replaced by an image without the words.

Only the word INDICES needed by the radio are kept (RADIO_INDICES: 15 of the 84; the others are left at the radio's reset value by the
firmware). Which words matter was found on one module (docs/screen-bluetooth.md section 8.9); whether other units agree is open.
"""
import glob
import hashlib
import os
import struct
import zlib

FW_END = 0x26000                      # the module's firmware area (the maker's, and our image without the radio)
FW_BIG = 0x30000                      # our image with the radio
BLOCK_OFFSET = 0x25F00                # the last 256 bytes of it: reserved for this block (our images stay below it)
BLOCK_SIZE = 0x100
MAGIC = b"OZRW"
VERSION = 1
RADIO_INDICES = tuple(range(0, 10)) + tuple(range(25, 30))
STOCK_TABLE_OFFSET = 0x23720          # in the maker's firmware image
STOCK_TABLE_WORDS = 84
# SHA-256 of the 84 table bytes (336) of firmware versions that were checked; a checksum identifies a version, it is not the data.
KNOWN_STOCK_TABLES = {
    "f490424d5474993b1b85daf584b85424da283f14bc9797ad98c68795a966ff4e",
}


def block_from_words(words):
    """The 256 byte block for the words (a list in RADIO_INDICES order, 32-bit ints)."""
    if len(words) != len(RADIO_INDICES):
        raise ValueError("wrong number of words")
    body = MAGIC + struct.pack("<BBH", VERSION, len(words), 0) + b"".join(struct.pack("<I", w & 0xFFFFFFFF) for w in words)
    body += struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)
    return body.ljust(BLOCK_SIZE, b"\xff")


def words_from_block(block):
    """The words of a valid block, or None (empty, wrong magic/version/count or CRC)."""
    n = 4 + 4 + 4 * len(RADIO_INDICES)
    if len(block) < n + 4 or block[:4] != MAGIC:
        return None
    version, count, _ = struct.unpack_from("<BBH", block, 4)
    if version != VERSION or count != len(RADIO_INDICES):
        return None
    if struct.unpack_from("<I", block, n)[0] != zlib.crc32(block[:n]) & 0xFFFFFFFF:
        return None
    return list(struct.unpack_from("<%dI" % count, block, 8))


def words_from_stock(data, known=None):
    """The words of the maker's firmware image `data` (at least STOCK_TABLE_OFFSET + the table), or None when the table there is
    not one of the checked versions."""
    known = KNOWN_STOCK_TABLES if known is None else known
    end = STOCK_TABLE_OFFSET + 4 * STOCK_TABLE_WORDS
    if len(data) < end:
        return None
    table = bytes(data[STOCK_TABLE_OFFSET:end])
    if hashlib.sha256(table).hexdigest() not in known:
        return None
    return [struct.unpack_from("<I", table, 4 * i)[0] for i in RADIO_INDICES]


def words_from_module(current, known=None):
    """-> (words, where): where is 'own' (our firmware's block), 'maker' (the maker's firmware) or 'none'."""
    for end in (FW_BIG, FW_END):                    # the block is the last 256 bytes of the image's area
        if len(current) >= end:
            w = words_from_block(bytes(current[end - BLOCK_SIZE:end]))
            if w is not None:
                return w, "own"
    w = words_from_stock(current, known)
    if w is not None:
        return w, "maker"
    return None, "none"


def backup_with_words(folder, known=None):
    """The newest backup of the module in `folder` that holds the words, or None."""
    there = [p for pre in ("screen_firmware_backup_", "screen_full_backup_") for p in glob.glob(os.path.join(glob.escape(folder), pre + "*.bin"))]
    for path in sorted(there, key=os.path.getmtime, reverse=True):
        try:
            with open(path, "rb") as f:
                data = f.read(FW_BIG)
        except OSError:
            continue
        if words_from_module(data, known)[0] is not None:
            return data
    return None


def block_is_empty(image):
    """True if the image's block is all 0xFF (what a release image must have)."""
    return bytes(image[-BLOCK_SIZE:]) == b"\xff" * BLOCK_SIZE


def patch_image(image, current, known=None, backups=None):
    """-> (image', sentence). image: the firmware that will be written (FW_END or FW_BIG bytes, block empty). current: what the module holds now.
    backups: the folder with the saved firmware of the module, looked at when the module does not have the words any more.
    If the words can be taken from the module they are put into the image's block (in memory), otherwise the image is returned
    unchanged and the radio stays off. The sentence never contains a word."""
    image = bytes(image)
    if len(image) != FW_END and len(image) < FW_BIG:
        raise ValueError("wrong image size")
    end = min(len(image), FW_BIG)                     # the block stays where it is when an image is bigger than FW_BIG
    if not block_is_empty(image[:end]):                     # a local test image that already carries its words: leave it alone
        return image, "Bluetooth radio data: already in the image."
    words, where = words_from_module(current, known)
    if words is None and backups:
        saved = backup_with_words(backups, known)
        if saved is not None:
            words, where = words_from_module(saved, known)[0], "backup"
    if words is None:
        return image, ("Bluetooth radio data: not found on this module (its firmware is a version this app does not know), "
                       "so the radio stays off. Everything else works.")
    out = bytearray(image)
    out[end - BLOCK_SIZE:end] = block_from_words(words)       # 0x25F00, or 0x2FF00 in the big one
    src = {"maker": "the module's own firmware", "own": "the firmware already on the module", "backup": "your backup of the module's own firmware"}[where]
    return bytes(out), "Bluetooth radio data: taken from %s (it stays on this module)." % src
