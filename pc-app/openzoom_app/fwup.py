"""Writes a new screen firmware while the one on the screen keeps running, so that the display shows how far it is (firmware/screen/app/fwup.h,
docs/screen-update.md). The screen keeps the new version in a free part of its memory, checks it, copies it into place and starts it.

Only our own firmware that knows this can do it; for all others write() says None and screenflash.flash goes through the boot ROM as before, which
also repairs whatever went wrong here. The module's radio words stay on the module: the screen puts them into the new version itself."""
import struct
import time
import zlib

from . import oza, radiowords

TARGET = 2                       # of an upload (oza.CMD_BEGIN)
INSTALL, SUM, HAS_WORDS = 8, 9, 10   # queries and orders of oza.CMD_CONTROL
MAGIC = b"OWU1"
SECTOR = 0x1000
WORDS = radiowords.FW_BIG - radiowords.BLOCK_SIZE
COMES_BACK_S = 90.0              # the copy takes some seconds; a sector that does not hold at once is repeated
COPY_S = 15.0                    # for the progress shown meanwhile


def package(image):
    """What is sent: a sector with the size, then the image."""
    return (MAGIC + struct.pack("<I", len(image))).ljust(SECTOR, b"\xff") + bytes(image)


def checksum(image):
    """The sum the screen gives for a firmware it runs: the radio words count as empty."""
    return zlib.crc32(image[:WORDS] + b"\xff" * radiowords.BLOCK_SIZE + image[WORDS + radiowords.BLOCK_SIZE:])


def _query(link, payload, timeout=3.0):
    """The value the screen answers, or None (no answer, or it does not know the question)."""
    try:
        st = oza._status(link.request(oza.CMD_CONTROL, b"\x00" + payload, timeout))
    except oza.OzaError:
        return None
    return st[1] if st and st[0] == 0 else None


def running(link, image):
    """The checksum over the first len(image) bytes of what the screen runs, or None."""
    return _query(link, struct.pack("<BI", SUM, len(image)))


def write(transport, image, progress=lambda fraction, text: None, cancelled=lambda: False, cancel=None, clock=time.monotonic, sleep=time.sleep):
    """-> a sentence about what happened, or None: this screen cannot do it (nothing was changed). Raises screenflash.FlashError."""
    from . import screenflash as F
    image = bytes(image)
    if len(image) < radiowords.FW_BIG:
        return None
    try:
        link = oza.UsbLink(transport)
        if not oza.is_openzoom_screen(link) or not _query(link, bytes([HAS_WORDS])):
            return None                                  # without radio words on the module the other way looks for them in the backups
    except oza.OzaError:
        return None
    want, now = checksum(image), running(link, image)
    if now is None:
        return None
    if now == want:
        return "The screen already has this firmware. Nothing was written."
    if cancelled():
        raise F.Cancelled("Cancelled. Nothing was written.")
    text = "Sending the new version. The screen shows how far it is, and keeps working if this is interrupted."
    progress(0.25, text)
    try:
        oza.upload(link, package(image), progress=lambda f: progress(0.25 + 0.55 * f, text), cancel=cancel, log=lambda m: None, target=TARGET)
    except oza.Cancelled:
        raise F.Cancelled("Cancelled. The screen keeps the version it has.")
    except oza.OzaError as e:
        raise F.FlashError("%s\n\nThe screen keeps the version it has. Start the update again." % e)
    text = "The screen puts the new version into place. Keep the cable in."
    progress(0.8, text)
    try:
        st = oza._status(link.request(oza.CMD_CONTROL, b"\x00" + bytes([INSTALL]) + b"INST" + struct.pack("<I", len(image)), 5.0))
    except oza.OzaError:
        st = None                                        # the answer may be lost: what the screen runs in the end tells
    if st and st[0]:
        raise F.FlashError("The screen did not accept the new version (%s). It keeps the one it has. Start the update again." % oza.STATUS_TEXT.get(st[0], st[0]))
    start = clock()
    while clock() - start < COMES_BACK_S:
        sleep(1.0)
        progress(0.8 + 0.17 * min(1.0, (clock() - start) / COPY_S), text)
        try:
            link.settle()
            if not oza.is_openzoom_screen(link):
                continue
        except oza.OzaError:
            continue
        now = running(link, image)
        if now == want:
            progress(1.0, "Done")
            return "The new version is on the screen and checked."
        if now is not None:
            raise F.FlashError("The screen still has the version it had. Nothing is broken: start the update again.")
    raise F.FlashError("The screen did not come back after the update. Nothing is broken for good: start the update again, it is then written the "
                       "older way (the screen stays dark meanwhile).")
