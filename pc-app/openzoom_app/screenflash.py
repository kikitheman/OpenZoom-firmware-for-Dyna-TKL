"""Writes the OpenZoom screen firmware to the screen module through the keyboard, and fetches it from the GitHub releases.

How it works (docs/screen-update.md, docs/investigation-screen-firmware.md): the keyboard talks to the module's boot ROM, which
only listens for a short time after the module starts. So the user takes the top half of the keyboard off (which unplugs the screen), the app arms the keyboard
(HID command 0x2C), and the keyboard answers the module's greeting as soon as the screen is connected again. The firmware area of
the module (the first 0x26000 bytes of its flash, where the boot ROM looks for its program) is then read, saved if it holds
somebody else's firmware, erased and written block by block and read back, block 0 (the image header) last. The boot ROM
itself cannot be written, so a failed write is repaired by running the same steps again.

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
TAG = b"OpenZoom screen firmware v5"     # in every image of ours (firmware/screen/app/screen.c, fw_tag)
ASSET = re.compile(r"^openzoom_screen_[\w.\-]+\.bin$")
HID_ID = 0x2C
ARM_WAIT_S = 125                 # the keyboard gives up after 2 minutes
(IDLE, ARMED, WAIT_OK, WAIT_ENABLE, WAIT_DATA, OPEN, WAIT_LEAVE, DONE, FAILED, WAIT_ERASE, WAIT_WRITE, STUCK, WAIT_INFO,
 WAIT_STATUS, WAIT_HASH) = range(15)
BUSY = {WAIT_ERASE, WAIT_WRITE, WAIT_INFO, WAIT_STATUS, WAIT_DATA, WAIT_HASH}
ERRORS = ("none", "The screen module did not greet the keyboard within 2 minutes. Was the top half of the keyboard taken off and put back on?",
          "The screen module did not answer (connect the screen a little later, or earlier).", "The module refused to read.",
          "The module's answer was wrong.", "The module did not leave its boot loader.", "Cancelled.",
          "The keyboard could not talk to the module.", "The module refused to erase or write.")


STEPS = ("Disconnect the screen: remove the top half of the keyboard, then put it back on",
         "Read the firmware on the screen module",
         "Write the changed parts and check them",
         "Start the screen")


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
    if len(data) not in (FW_END, FW_BIG):
        raise U.UpdateError("The screen firmware has the wrong size (%d bytes, not %d). Nothing was written." % (len(data), FW_END))
    if data.count(TAG) != 1:
        raise U.UpdateError("This file is not an OpenZoom screen firmware. Nothing was written.")


def prepare(rel, workdir, progress=None):
    """Download and check the screen firmware of the release. -> (path, sha256)."""
    asset, sasset = find_screen_assets(rel)
    os.makedirs(workdir, exist_ok=True)
    try:
        want = U.parse_sha(U._get(sasset["browser_download_url"]).decode("utf-8", "replace"))
    except U.UpdateError:
        raise
    except Exception as e:
        raise U.UpdateError("Could not download the checksum: %s" % e)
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


def flash(transport, image, progress=lambda fraction, text: None, cancel=None, backup_dir=None, clock=time.monotonic, sleep=time.sleep):
    """Writes the image (FW_END or FW_BIG bytes, ours) to the module. progress(0..1, text). cancel: threading.Event, honoured until the first
    write. -> a sentence about what happened. Raises FlashError; after a write that did not finish the module stays in its boot
    loader and the same call repairs it."""
    try:
        check_image(bytes(image))
    except U.UpdateError as e:
        raise FlashError(str(e))
    rom = Rom(transport, clock, sleep)
    cancelled = lambda: cancel is not None and cancel.is_set()
    stale = rom.ask(1)
    if stale[2] not in (IDLE, DONE, FAILED, STUCK):      # a session of an earlier, interrupted run: one clean abort, then look again
        abort_session(rom)
        stale = rom.ask(1)
    if stale[2] not in (IDLE, DONE, FAILED):
        raise FlashError("The keyboard is busy with another screen session. Unplug and re-plug the keyboard's USB cable, then try again.")
    if rom.ask(0, (0).to_bytes(4, "little") + PAGE.to_bytes(2, "little") + bytes([1, 0x5A, 0xA5]))[2] != 1:
        raise FlashError("The keyboard is busy with another screen session. Unplug and re-plug its USB cable, then try again.")
    ended = [False]                                       # True once the keyboard's session is over (left, or aborted)
    try:                                                  # from here on ANY exit (error, cancel, Ctrl+C, SystemExit) ends the session
        return _session(rom, image, progress, cancelled, backup_dir, clock, sleep, ended)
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


def _session(rom, image, progress, cancelled, backup_dir, clock, sleep, ended):
    if not rom.step()[1] & 0x40:
        rom.ask(3)
        ended[0] = True
        raise NotSupported("This keyboard's firmware cannot write the screen module. Update the keyboard firmware first "
                           "(Settings > Update firmware), then try again.")
    start = clock()
    progress(0.0, "Take the top half of the keyboard off so the screen is disconnected, then put it back on.")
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
        left = max(0, int(ARM_WAIT_S - (clock() - start)))
        progress(0.0, "Waiting for the module: put the top half of the keyboard back on (%d s left)" % left)
        sleep(0.3)
    modified = False
    try:
        progress(0.02, "Reading the firmware on the module")
        current = bytearray()
        size = len(image)
        for a in range(0, size, BLOCK):
            if cancelled():
                raise Cancelled("Cancelled. Nothing was written.")
            current += rom.read_block(a)
            progress(0.02 + 0.2 * (a + BLOCK) / size, "Reading the firmware on the module")
        current = bytes(current)
        source = current
        if size == FW_END and TAG in current and radiowords.words_from_module(current)[1] == "none":
            # a small image over our big one: the words are at the end of the big area
            source = current + b"".join(rom.read_block(a) for a in range(FW_END, FW_BIG, BLOCK))
        image, radio_note = radiowords.patch_image(image, source)   # the radio words come from the module itself (docs/screen-bluetooth.md 8.10)
        if current == bytes(image):
            _leave(rom, ended)
            return "The screen already has this firmware. Nothing was written. " + radio_note
        saved = ""
        if TAG not in current and current != b"\xff" * size and backup_dir:
            saved = save_backup(current, backup_dir)
            progress(0.23, "Saved the module's own firmware to " + saved)
        sr1, sr2 = rom.status()
        if sr2 != 0x02:
            raise FlashError("The module's flash chip answers differently than expected (SR2 0x%02X). Nothing was written." % sr2)
        rom.protect(False)
        sr1, sr2 = rom.status()
        if sr1 & 0x7C or sr2 != 0x02:
            rom.protect(True)
            raise FlashError("The flash chip did not unlock. Nothing was written.")
        # blocks above FW_END first: older keyboard firmware refuses them, and then nothing has been touched yet
        order = [a for a in list(range(FW_END, size, BLOCK)) + list(range(BLOCK, FW_END, BLOCK)) + [0]   # header last
                 if current[a:a + BLOCK] != bytes(image[a:a + BLOCK])]                 # blocks that are already right are left alone
        modified = True
        for n, a in enumerate(order):
            if cancelled() and n == 0:
                modified = False
                rom.protect(True)
                raise Cancelled("Cancelled. Nothing was written.")
            want = bytes(image[a:a + BLOCK])
            for attempt in (1, 2):
                try:
                    rom.erase(a)
                except FlashError:
                    if n == 0 and a >= FW_END:
                        modified = False
                        rom.protect(True)
                        raise FlashError("Update the keyboard firmware first: this screen firmware is bigger than the keyboard allows. "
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
        rom.protect(True)
        progress(0.98, "Starting the screen")
        _leave(rom, ended)
    except FlashError as e:
        if modified:
            raise FlashError("%s\n\nThe module stays in its boot loader and the screen stays dark. Nothing is broken for good: take the "
                             "top half of the keyboard off, start the update again and put it back on." % e)
        try:
            _leave(rom, ended)
        except FlashError:
            pass
        raise
    progress(1.0, "Done")
    return "Written and read back identical: %d of %d blocks (the others were already right).%s %s" % (
        len(order), size // BLOCK, (" The module's own firmware is saved in " + saved) if saved else "", radio_note)
