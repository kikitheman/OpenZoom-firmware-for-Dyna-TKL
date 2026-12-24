"""Writes the OpenZoom screen firmware to the screen module through the keyboard, and fetches it from the GitHub releases.

How it works (docs/screen-update.md, docs/investigation-screen-firmware.md): the keyboard talks to the module's boot ROM, which
only listens for a short time after the module starts. So the app asks our screen firmware to start again (command 0x7E, firmware/screen/app/to_rom.h) and arms
the keyboard (HID command 0x2C), which answers the module's greeting. If the screen does not do it (the maker's firmware, an older or a hanging one) the user
takes the top half of the keyboard off and puts it back on, which does the same. The firmware area of
the module (the first 0x26000 bytes of its flash, where the boot ROM looks for its program) is then read, saved if it holds
somebody else's firmware, erased and written block by block and read back, block 0 (the image header) last. The boot ROM
itself cannot be written, so a failed write is repaired by running the same steps again.
A screen that already runs a firmware of ours with this gets a new one while it runs, with the progress on its display (fwup.py).

No tkinter here (the dialog is screenflash_dialog.py). Needs a keyboard firmware built with ZD_SCREEN_ROM=yes
ZD_SCREEN_ROM_RESTORE=yes (the releases are)."""
import hashlib
import os
import re
import time

from . import radiowords
from . import updater as U

FW_END = 0x26000                 # the firmware area of the module
FW_BIG = radiowords.FW_BIG       # the area of our image with the radio (needs keyboard firmware that allows it)
BLOCK, PAGE = 0x1000, 256
FW_MAX = 0x1FF000                # the largest screen firmware: the screen takes a new one in 2 MB, with a sector in front (oza_upload.h)
MAKER_END = 0xB40000             # up to here the maker's firmware keeps its data; our GIF and theme areas begin below it
FLASH_SIZE = 0x1000000           # the module's whole flash chip
CHUNK = 0x10000                  # piece size of the full backup
KEYS = (0xFFB000, 0xFFD000)      # the Bluetooth key store: the keyboard never reads it out (zd_screen_rom.c)
FULL_PREFIX = "screen_full_backup_"
TAG = b"OpenZoom screen firmware v5"     # in every image of ours (firmware/screen/app/screen.c, fw_tag)
ASSET = re.compile(r"^openzoom_screen_[\w.\-]+\.bin$")
HID_ID = 0x2C
RESTART_CMD, RESTART_WORD = 0x7E, b"\x00TOROM5A"
RESTART_WAIT_S = 4.0             # no greeting by then: the screen does not restart by itself
ARM_WAIT_S = 125                 # the keyboard gives up after 2 minutes
(IDLE, ARMED, WAIT_OK, WAIT_ENABLE, WAIT_DATA, OPEN, WAIT_LEAVE, DONE, FAILED, WAIT_ERASE, WAIT_WRITE, STUCK, WAIT_INFO,
 WAIT_STATUS, WAIT_HASH) = range(15)
BUSY = {WAIT_ERASE, WAIT_WRITE, WAIT_INFO, WAIT_STATUS, WAIT_DATA, WAIT_HASH}
ERRORS = ("none", "The screen module did not greet the keyboard within 2 minutes. Was the top half of the keyboard taken off and put back on?",
          "The screen module did not answer (connect the screen a little later, or earlier).", "The module refused to read.",
          "The module's answer was wrong.", "The module did not leave its boot loader.", "Cancelled.",
          "The keyboard could not talk to the module.", "The module refused to erase or write.")


STEPS = ("Connect to the screen (if it does not answer by itself, this page asks you to take the top half off)",
         "Read the screen module (the first time: a full backup, about an hour)",
         "Write the changed parts and check them",
         "Start the screen")


TOP_OFF = "Take the top half of the keyboard off so the screen is disconnected, then put it back on."


def step_of(frac):
    """Which of STEPS the progress (0..1 of flash()) belongs to (shared by the classic dialog and the Qt interface)."""
    return 0 if frac <= 0 else 1 if frac < 0.245 else 2 if frac < 0.98 else 3


class FlashError(Exception):
    pass


class Cancelled(FlashError):
    pass


class NotSupported(FlashError):
    """The keyboard's firmware cannot write the screen module (or does not answer)."""


# ---------------------------------------------------------------- the file from the release

def find_screen_assets(rel):
    """(image asset, checksum asset) of the screen firmware of a release, or raise."""
    by_name = {a["name"]: a for a in rel.get("assets", [])}
    for name, a in sorted(by_name.items()):
        if ASSET.match(name) and name + ".sha256" in by_name:
            return a, by_name[name + ".sha256"]
    raise U.UpdateError("This release has no screen firmware (openzoom_screen_*.bin with a checksum file).")


def backup_dir():
    """Where the module's own firmware is saved before it is replaced (user folder, not the app folder)."""
    return os.path.join(os.path.expanduser("~"), "OpenZoom", "backups")


def release_info(rel):
    """(tag, sha256 of the screen firmware, file name) of a release, for the 'is there a newer one' notice."""
    asset, sasset = find_screen_assets(rel)
    try:
        sha = U.parse_sha(U._get(sasset["browser_download_url"]).decode("utf-8", "replace"))
    except U.UpdateError:
        raise
    except Exception as e:
        raise U.UpdateError("Could not download the checksum: %s" % e)
    return rel.get("tag_name", "?"), sha, asset["name"]


def update_state(installed_sha, installed_tag, info):
    """-> (state, sentence). state: unknown (this app has not written or confirmed the screen's firmware yet), current or newer.
    Compared by checksum: a release that carries the very same screen firmware as before is not 'newer'."""
    tag, sha, _ = info
    if not installed_sha:
        return "unknown", "Screen firmware: not checked yet. The newest release has %s; press Update screen firmware... to check and install it." % tag
    if installed_sha == sha:
        return "current", "Screen firmware: up to date (%s)." % (installed_tag or tag)
    return "newer", "Newer screen firmware available: %s. Press Update screen firmware... to install it." % tag


def check_image(data: bytes):
    """Only ever write what is the right size and ours."""
    if not (len(data) == FW_END or FW_BIG <= len(data) <= FW_MAX and len(data) % BLOCK == 0):
        raise U.UpdateError("The screen firmware has the wrong size (%d bytes, not %d). Nothing was written." % (len(data), FW_END))
    if data.count(TAG) != 1:
        raise U.UpdateError("This file is not an OpenZoom screen firmware. Nothing was written.")


def prepare(rel, workdir, progress=None):
    """Download and check the screen firmware of the release. -> (path, sha256)."""
    asset, sasset = find_screen_assets(rel)
    os.makedirs(workdir, exist_ok=True)
    want = U.checksum(rel, asset, sasset)
    path = os.path.join(workdir, asset["name"])
    U.download(asset["browser_download_url"], path, progress)
    got = U.sha256_file(path)
    if got != want:
        raise U.UpdateError("The downloaded file does not match its checksum. Nothing was written.")
    with open(path, "rb") as f:
        check_image(f.read())
    return path, got


# ---------------------------------------------------------------- the keyboard's boot loader session

class Rom:
    """HID command 0x2C: questions to the keyboard, which talks to the module's boot ROM. t: hid.Transport (write, read)."""

    def __init__(self, transport, clock=time.monotonic, sleep=time.sleep):
        self.t, self.clock, self.sleep = transport, clock, sleep

    def ask(self, sub, extra=b""):
        """-> the keyboard's 32 byte answer: [0] 0x2C, [1] sub, [2] accepted (or the step), [3] error and flags (0x80 data, 0x40 restore build)."""
        pkt = (bytes([HID_ID, sub]) + bytes(extra)).ljust(32, b"\0")
        while self.t.read(0):                        # what the keyboard sent on its own (already there, no waiting: ~4000 asks per update)
            pass
        if not self.t.write(pkt):
            raise FlashError("Writing to the keyboard failed (was it unplugged?).")
        end = self.clock() + 1.0
        while self.clock() < end:
            r = self.t.read(0.2)
            if r == b"":
                raise FlashError("Reading from the keyboard failed (was it unplugged?).")
            if r and len(r) >= 8 and r[0] == HID_ID and r[1] == sub:
                return bytes(r)
        raise NotSupported("The keyboard did not answer. Its firmware may not have the screen update (update the keyboard first), "
                           "or another program is using it.")

    def step(self):
        r = self.ask(1)
        return r[2], r[3], r

    def wait_open(self, busy, what, seconds=3.0):
        end = self.clock() + seconds
        while True:
            step, err, r = self.step()
            if step != busy:
                break
            if self.clock() > end:
                raise FlashError("%s: no answer from the module." % what)
            self.sleep(0.002)
        if step != OPEN:
            raise FlashError("%s: the session ended (%s)." % (what, ERRORS[err & 0x3F] if (err & 0x3F) < len(ERRORS) else "error %d" % (err & 0x3F)))
        return r

    def fetch(self, n):
        data = b""
        while len(data) < n:
            c = self.ask(2, len(data).to_bytes(2, "little"))
            if c[4] == 0:
                break
            data += bytes(c[5:5 + c[4]])
        return data

    def read(self, addr):
        if self.ask(4, addr.to_bytes(4, "little") + PAGE.to_bytes(2, "little"))[2] != 1:
            raise FlashError("The keyboard refused to read at 0x%X." % addr)
        r = self.wait_open(WAIT_DATA, "Reading 0x%X" % addr)
        if not r[3] & 0x80:
            raise FlashError("Reading failed at 0x%X." % addr)
        data = self.fetch(PAGE)
        if len(data) != PAGE:
            raise FlashError("Short read at 0x%X." % addr)
        return data

    def read_block(self, addr):
        return b"".join(self.read(addr + i) for i in range(0, BLOCK, PAGE))

    def erase(self, addr):
        if self.ask(7, addr.to_bytes(4, "little"))[2] != 1:
            raise FlashError("The keyboard refused to erase 0x%X." % addr)
        self.wait_open(WAIT_ERASE, "Erasing 0x%X" % addr)

    def write(self, addr, data):
        for o in range(0, len(data), 26):
            c = data[o:o + 26]
            if self.ask(8, o.to_bytes(2, "little") + bytes([len(c)]) + c)[2] != 1:
                raise FlashError("The keyboard refused the data.")
        if self.ask(9, addr.to_bytes(4, "little") + len(data).to_bytes(2, "little"))[2] != 1:
            raise FlashError("The keyboard refused to write at 0x%X." % addr)
        self.wait_open(WAIT_WRITE, "Writing 0x%X" % addr)

    def md5(self, addr, n):
        """The module's own MD5 of n bytes of its flash (at most 1 MB)."""
        if self.ask(12, addr.to_bytes(4, "little") + n.to_bytes(4, "little"))[2] != 1:
            raise NotSupported("This keyboard's firmware cannot check the screen's storage. Update the keyboard firmware first.")
        r = self.wait_open(WAIT_HASH, "Checking 0x%X" % addr, 10.0)
        digest = self.fetch(16) if r[3] & 0x80 else b""
        if len(digest) != 16:
            raise FlashError("Checking failed at 0x%X." % addr)
        return digest

    def status(self):
        """-> (SR1, SR2) of the flash chip."""
        if self.ask(10, bytes([0x1B]))[2] != 1:
            raise FlashError("The keyboard refused the status query.")
        r = self.wait_open(WAIT_INFO, "Status query")
        if r[25] != 0x1C:
            raise FlashError("The flash chip's status answer was unexpected.")
        return r[30], r[31]

    def protect(self, on):
        if self.ask(11, bytes([1 if on else 0]))[2] != 1:
            raise FlashError("The keyboard refused the status write.")
        self.wait_open(WAIT_STATUS, "Status write")

    def leave(self):
        self.ask(5)
        self.sleep(0.5)


def save_backup(data, folder, when=time.strftime):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "screen_firmware_backup_%s_%s.bin" % (when("%Y%m%d_%H%M%S"), hashlib.sha256(data).hexdigest()[:8]))
    with open(path, "wb") as f:
        f.write(data)
    with open(path, "rb") as f:
        if f.read() != data:
            raise FlashError("The backup file could not be written.")
    return path


# ---------------------------------------------------------------- the full backup

def backup_chunks():
    """(address, length) of every piece of the flash a full backup holds: all of it but the key store."""
    for a in range(0, FLASH_SIZE, CHUNK):
        end = a + CHUNK
        if a < KEYS[1] and end > KEYS[0]:
            for lo, hi in ((a, KEYS[0]), (KEYS[1], end)):
                if hi > lo:
                    yield lo, hi - lo
        else:
            yield a, CHUNK


def full_backups(folder):
    """The finished full backups in folder, newest first: 16 MB files that match their .sha256."""
    try:
        names = sorted((n for n in os.listdir(folder) if n.startswith(FULL_PREFIX) and n.endswith(".bin")), reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        path = os.path.join(folder, n)
        try:
            with open(path + ".sha256") as f:
                want = f.read().split()[0]
            if os.path.getsize(path) == FLASH_SIZE and U.sha256_file(path) == want:
                out.append(path)
        except (OSError, IndexError):
            continue
    return out


def _md5(data):
    return hashlib.md5(data).digest()


def full_backup(rom, folder, progress, cancelled, when=time.strftime):
    """Saves the module's whole flash. -> the file. A backup of this module that is already there is kept (told by 1 MB of the maker's
    data). Blank pieces are not read, only checked. An interrupted run goes on where it stopped: every piece is compared with the
    module's own checksum."""
    probe = (0x80000, 0x100000)
    have = full_backups(folder)
    if have:
        now = rom.md5(*probe)
        for path in have:
            with open(path, "rb") as f:
                f.seek(probe[0])
                if _md5(f.read(probe[1])) == now:
                    return path
    os.makedirs(folder, exist_ok=True)
    part = os.path.join(folder, FULL_PREFIX + "unfinished.part")
    if not os.path.exists(part) or os.path.getsize(part) != FLASH_SIZE:
        with open(part, "wb") as f:
            f.write(b"\xff" * FLASH_SIZE)
    chunks = list(backup_chunks())
    with open(part, "r+b") as f:
        for k, (a, n) in enumerate(chunks):
            if cancelled():
                raise Cancelled("Cancelled. Nothing was written to the screen; the backup goes on from here next time.")
            want = rom.md5(a, n)
            f.seek(a)
            if _md5(f.read(n)) != want:
                data = bytearray()
                for b in range(a, a + n, BLOCK):
                    if cancelled():
                        raise Cancelled("Cancelled. Nothing was written to the screen; the backup goes on from here next time.")
                    data += rom.read_block(b)
                    progress((k + (b - a) / n) / len(chunks))
                if _md5(data) != want:
                    raise FlashError("The backup of 0x%X did not match the module. Nothing was written; try again." % a)
                f.seek(a)
                f.write(data)
                f.flush()
            progress((k + 1) / len(chunks))
    sha = U.sha256_file(part)
    path = os.path.join(folder, "%s%s_%s.bin" % (FULL_PREFIX, when("%Y%m%d_%H%M%S"), sha[:8]))
    os.replace(part, path)
    with open(path + ".sha256", "w") as f:
        f.write("%s  %s\n" % (sha, os.path.basename(path)))
    return path


def flash(transport, image, progress=lambda fraction, text: None, cancel=None, backup_dir=None, clock=time.monotonic, sleep=time.sleep):
    """Writes the image (ours) to the module. progress(0..1, text). cancel: threading.Event, honoured until the first
    write. -> a sentence about what happened. Raises FlashError; after a write that did not finish the module stays in its boot
    loader and the same call repairs it."""
    try:
        check_image(bytes(image))
    except U.UpdateError as e:
        raise FlashError(str(e))
    cancelled = lambda: cancel is not None and cancel.is_set()
    from . import fwup
    said = fwup.write(transport, image, progress, cancelled, cancel, clock, sleep)     # while the screen runs, if its firmware can
    if said:
        return said
    return _armed(transport, clock, sleep,
                  lambda rom, ended: _session(rom, image, progress, cancelled, backup_dir, clock, sleep, ended))


def _ask_restart(transport, sleep):
    """Asks the screen to start again so that its boot ROM greets the keyboard. -> True if it will (0.4 s after the cable went quiet, so arm the
    keyboard at once). Only our own firmware is asked: the maker's never gets this command. Never raises: without it the user cuts the power."""
    from . import oza
    try:
        link = oza.UsbLink(transport)
        if not oza.is_openzoom_screen(link):
            return False
        for n in range(3):
            answer = link.request(RESTART_CMD, RESTART_WORD, 0.8)
            if not answer or len(answer) < 2 or answer[0] != 0xFE or answer[1] != 1:
                return bool(answer) and bytes(answer[:2]) == b"\xfe\x00"
            sleep(1.0)                                    # 1: busy with an upload that is just ending
    except oza.OzaError:
        pass
    return False


def _armed(transport, clock, sleep, session):
    """Arms the keyboard, runs session(rom, ended) and ends the keyboard's session whatever happens."""
    rom = Rom(transport, clock, sleep)
    stale = rom.ask(1)
    if stale[2] not in (IDLE, DONE, FAILED, STUCK):      # a session of an earlier, interrupted run: one clean abort, then look again
        abort_session(rom)
        stale = rom.ask(1)
    if stale[2] not in (IDLE, DONE, FAILED):
        raise FlashError("The keyboard is busy with another screen session. Unplug and re-plug the keyboard's USB cable, then try again.")
    rom.restarts = _ask_restart(transport, sleep)
    if rom.ask(0, (0).to_bytes(4, "little") + PAGE.to_bytes(2, "little") + bytes([1, 0x5A, 0xA5]))[2] != 1:
        raise FlashError("The keyboard is busy with another screen session. Unplug and re-plug its USB cable, then try again.")
    ended = [False]                                       # True once the keyboard's session is over (left, or aborted)
    try:                                                  # from here on ANY exit (error, cancel, Ctrl+C, SystemExit) ends the session
        return session(rom, ended)
    finally:
        if not ended[0]:
            abort_session(rom)


def abort_session(rom):
    """Best effort: tell the keyboard to leave the screen session (HID 0x2C sub 3). Never raises. The keyboard only listens to the
    abort between two module commands, so a running one is waited for first (at most ~1.5 s). A STUCK session is left alone:
    for the keyboard an abort there means 'the module was power-cycled', which only the user can confirm."""
    try:
        for _ in range(30):
            step = rom.step()[0]
            if step not in BUSY:
                break
            rom.sleep(0.05)
        if step == STUCK:
            return False
        rom.ask(3)
        return True
    except Exception:
        return False


def _leave(rom, ended):
    rom.leave()
    ended[0] = True


def _wait_for_module(rom, progress, cancelled, clock, sleep, ended):
    if not rom.step()[1] & 0x40:
        rom.ask(3)
        ended[0] = True
        raise NotSupported("This keyboard's firmware cannot write the screen module. Update the keyboard firmware first "
                           "(Updates page), then try again.")
    start = clock()
    by_itself = rom.restarts
    progress(0.0, "The screen restarts by itself. Leave the keyboard as it is." if by_itself else TOP_OFF)
    while True:
        step, err, _ = rom.step()
        if step == OPEN:
            break
        if step in (DONE, FAILED, STUCK, IDLE) or (err & 0x3F):
            raise FlashError(ERRORS[err & 0x3F] if (err & 0x3F) < len(ERRORS) and err & 0x3F else "The keyboard ended the session (step %d)." % step)
        if cancelled():
            rom.ask(3)
            ended[0] = True
            raise Cancelled("Cancelled. Nothing was written.")
        if by_itself and clock() - start > RESTART_WAIT_S:
            by_itself = False
            progress(0.0, TOP_OFF)
        if by_itself:
            sleep(0.05)
            continue
        left = max(0, int(ARM_WAIT_S - (clock() - start)))
        progress(0.0, "%s (%d s left)" % (TOP_OFF, left))
        sleep(0.3)


class _Untouched(FlashError):
    """Refused before the first block was changed."""


class _CancelledUntouched(Cancelled, _Untouched):
    pass


def _write_blocks(rom, image, order, progress, cancelled):
    """Erases, writes and reads back the blocks of image listed in order (flash unlocked)."""
    for n, a in enumerate(order):
        if cancelled() and n == 0:
            rom.protect(True)
            raise _CancelledUntouched("Cancelled. Nothing was written.")
        want = bytes(image[a:a + BLOCK])
        for attempt in (1, 2):
            try:
                rom.erase(a)
            except FlashError:
                if n == 0 and a >= FW_END:
                    rom.protect(True)
                    raise _Untouched("Update the keyboard firmware first: this screen firmware is bigger than the keyboard allows. "
                                     "Nothing was written.")
                raise
            for p in range(0, BLOCK, PAGE):
                page = want[p:p + PAGE]
                if page != b"\xff" * PAGE:
                    rom.write(a + p, page)
            if rom.read_block(a) == want:
                break
        else:
            raise FlashError("Block 0x%05X could not be written correctly." % a)
        progress(0.25 + 0.72 * (n + 1) / len(order), "Writing the screen firmware (%d of %d)" % (n + 1, len(order)))


def _session(rom, image, progress, cancelled, backup_dir, clock, sleep, ended):
    _wait_for_module(rom, progress, cancelled, clock, sleep, ended)
    modified = False
    try:
        progress(0.02, "Reading the firmware on the module")
        current = bytearray()
        size = len(image)
        for a in range(0, min(size, FW_BIG), BLOCK):
            if cancelled():
                raise Cancelled("Cancelled. Nothing was written.")
            current += rom.read_block(a)
            progress(0.02 + 0.08 * (a + BLOCK) / min(size, FW_BIG), "Reading the firmware on the module")
        for a in range(FW_BIG, size, BLOCK):          # a bigger image: the module only says which blocks differ
            if cancelled():
                raise Cancelled("Cancelled. Nothing was written.")
            want = bytes(image[a:a + BLOCK])
            current += want if rom.md5(a, BLOCK) == _md5(want) else bytes(b ^ 0xFF for b in want)
        current = bytes(current)
        source = current
        if size == FW_END and TAG in current and radiowords.words_from_module(current)[1] == "none":
            # a small image over our big one: the words are at the end of the big area
            source = current + b"".join(rom.read_block(a) for a in range(FW_END, FW_BIG, BLOCK))
        image, radio_note = radiowords.patch_image(image, source, backups=backup_dir)   # the radio words come from the module itself (docs/screen-bluetooth.md 8.10)
        if current == bytes(image):
            _leave(rom, ended)
            return "The screen already has this firmware. Nothing was written. " + radio_note
        saved = ""
        if TAG not in current and current != b"\xff" * size and backup_dir:
            # first change away from the maker's firmware: the whole flash is saved before anything is written
            t0 = clock()

            def part(f):
                left = (clock() - t0) * (1 - f) / f / 60 if f > 0.05 else None
                progress(0.1 + 0.135 * f, "Full backup of the screen module: %d%%%s. Leave it connected." %
                         (100 * f, "" if left is None else ", about %d min left" % (left + 1)))
            saved = full_backup(rom, backup_dir, part, cancelled)
            progress(0.24, "Saved the whole screen module to " + saved)
        sr1, sr2 = rom.status()
        if sr2 != 0x02:
            raise FlashError("The module's flash chip answers differently than expected (SR2 0x%02X). Nothing was written." % sr2)
        rom.protect(False)
        sr1, sr2 = rom.status()
        if sr1 & 0x7C or sr2 != 0x02:
            rom.protect(True)
            raise FlashError("The flash chip did not unlock. Nothing was written.")
        # blocks above FW_END first: older keyboard firmware refuses them, and then nothing has been touched yet
        order = [a for a in list(range(size - BLOCK, FW_END - 1, -BLOCK)) + list(range(BLOCK, FW_END, BLOCK)) + [0]   # header last
                 if current[a:a + BLOCK] != bytes(image[a:a + BLOCK])]                 # blocks that are already right are left alone
        modified = True
        _write_blocks(rom, image, order, progress, cancelled)
        rom.protect(True)
        progress(0.98, "Starting the screen")
        _leave(rom, ended)
    except FlashError as e:
        if modified and not isinstance(e, _Untouched):
            raise FlashError("%s\n\nThe module stays in its boot loader and the screen stays dark. Nothing is broken for good: take the "
                             "top half of the keyboard off, start the update again and put it back on." % e)
        try:
            _leave(rom, ended)
        except FlashError:
            pass
        raise
    progress(1.0, "Done")
    return "Written and read back identical: %d of %d blocks (the others were already right).%s %s" % (
        len(order), size // BLOCK, (" A full backup of the screen module is saved in " + saved) if saved else "", radio_note)


# ---------------------------------------------------------------- back to the maker's firmware

def read_full_backup(path):
    """The 16 MB of a full backup that may be written back, or raise."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise FlashError("The backup file could not be read. Nothing was written.")
    if len(data) != FLASH_SIZE:
        raise FlashError("This is not a full backup of the screen module (it must be exactly 16 MB). Nothing was written.")
    try:                                              # the checksum file the app saves beside it; a backup from elsewhere may not have one
        with open(path + ".sha256") as f:
            want = f.read().split()[0]
    except (OSError, IndexError):
        want = None
    if want is not None and hashlib.sha256(data).hexdigest() != want:
        raise FlashError("The backup is damaged (its checksum does not match). Nothing was written.")
    if TAG in data[:FW_BIG] or data[:BLOCK] == b"\xff" * BLOCK:
        raise FlashError("This backup does not hold the original screen firmware. Nothing was written.")
    return data


def default_backup(folder):
    """The newest full backup in the folder the app saves them to, or '' (it is offered when the user picks the file to restore)."""
    found = full_backups(folder)
    return found[0] if found else ""


def restore(transport, path, progress=lambda fraction, text: None, cancel=None, clock=time.monotonic, sleep=time.sleep):
    """Writes the maker's firmware and data back from a full backup: every block below MAKER_END that differs. The pairing key and
    what OpenZoom stored above are not touched (the maker's firmware does not use it); a GIF and the first part of a theme are overwritten."""
    data = read_full_backup(path)
    cancelled = lambda: cancel is not None and cancel.is_set()

    def session(rom, ended):
        _wait_for_module(rom, progress, cancelled, clock, sleep, ended)
        modified = False
        try:
            order = []
            for a in range(0, MAKER_END, CHUNK):
                if cancelled():
                    raise Cancelled("Cancelled. Nothing was written.")
                progress(0.02 + 0.22 * a / MAKER_END, "Comparing the screen module with the backup")
                if rom.md5(a, CHUNK) != _md5(data[a:a + CHUNK]):
                    order += [b for b in range(a, a + CHUNK, BLOCK) if rom.md5(b, BLOCK) != _md5(data[b:b + BLOCK])]
            if not order:
                _leave(rom, ended)
                return "The screen already holds the original firmware. Nothing was written."
            order.sort(reverse=True)                      # block 0 (the header) last
            if rom.status()[1] != 0x02:
                raise FlashError("The module's flash chip answers differently than expected. Nothing was written.")
            rom.protect(False)
            sr1, sr2 = rom.status()
            if sr1 & 0x7C or sr2 != 0x02:
                rom.protect(True)
                raise FlashError("The flash chip did not unlock. Nothing was written.")
            modified = True
            _write_blocks(rom, data, order, progress, cancelled)
            rom.protect(True)
            progress(0.98, "Starting the screen")
            _leave(rom, ended)
        except FlashError as e:
            if modified and not isinstance(e, _Untouched):
                raise FlashError("%s\n\nThe screen stays dark until this has finished: take the top half off, start the restore "
                                 "again and put it back on." % e)
            try:
                _leave(rom, ended)
            except FlashError:
                pass
            raise
        progress(1.0, "Done")
        return "The original screen firmware is back: %d blocks written and read back identical." % len(order)
    return _armed(transport, clock, sleep, session)
