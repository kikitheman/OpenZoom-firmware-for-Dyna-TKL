"""Key provisioning for the screen module's Bluetooth link: key generation, the PC's own key store, and the frames that carry the
key over the cable (USB -> keyboard -> screen). Design, threat model and the physical-confirmation steps: docs/screen-bluetooth.md 8.12.

STATUS: tested on the PC against the firmware's C code (firmware/screen/app/test/oks_host.c) and with fake links. NEVER RUN against a real
keyboard or module: neither the keyboard gate (zd_provision.c) nor the screen side exists on hardware yet.

The flow (nothing here writes anything until the owner holds a key chord on the keyboard):
  1. owner holds Left+Right Ctrl and Left+Right Shift for 3 s: the keyboard opens a 60 s window and the screen says PAIR OPEN
  2. Provisioner.begin(): makes a NEW key, keeps it as "pending" in the PC key store, sends it once; the screen shows NEW KEY xxxx and
     begin() returns the same id: the owner compares the two
  3. owner holds the same chord again: the screen stores the key; Provisioner.wait_commit() sees KEY xxxx and makes the pending key the active one
Revoking is two holds of Left+Right Ctrl and Left+Right Alt on the keyboard; the PC cannot do it. No command ever reads the key back.

The PC's key store (KeyStore) never lives in settings.json and is not in the roaming profile: default directory %LOCALAPPDATA%\\OpenZoom\\keys
(created on the first save, never by importing this module). On Windows the key is encrypted with DPAPI for the current Windows user
(ctypes only), so another user account or a copy of the file on another PC cannot read it; a program running as the SAME user can (as
it could read any of that user's files). Elsewhere the file is created with mode 0600 and refused if group or others can read it.
"""
import hashlib
import hmac
import os
import struct
import sys
import time
import zlib

from . import wireless_proto as P

CMD_PROV = 0x68
OP_OFFER, OP_QUERY, OP_ABORT = 1, 2, 3
KEY_LEN = P.KEY_LEN

# status codes (ble_provision_rx.h)
S_OK, S_BAD, S_CLOSED, S_CRC, S_BUSY = 0, 1, 2, 3, 4
STATUS_TEXT = {
    S_OK: "ok",
    S_BAD: "the screen did not understand the frame",
    S_CLOSED: "the pairing window is not open (hold Left+Right Ctrl and Left+Right Shift on the keyboard for 3 seconds first)",
    S_CRC: "the key arrived damaged",
    S_BUSY: "the screen already holds another key waiting for confirmation (hold the chord to accept it, or wait one minute)",
}
LAST_TEXT = {0: "", 1: "saved", 2: "revoked", 3: "timed out", 4: "the screen could not store the key"}
# flags
F_HAS_KEY, F_OPEN, F_STAGED, F_REVOKE, F_FAULT, F_RESET = 1, 2, 4, 8, 16, 32


class ProvisionError(Exception):
    """Something the user can act on; the message says what."""


def key_id(key: bytes) -> str:
    """16-bit id of a key ('xxxx', shown on the screen as KEY xxxx / NEW KEY xxxx). Same function as ble_link.key_id."""
    return P._hmac(key, b"OZW1 keyid")[:2].hex()


def new_key() -> bytes:
    return P.new_key()


# ---------------------------------------------------------------- frames

def build_offer(key: bytes) -> bytes:
    """Payload of command 0x68 op 01: 00 01 key_id(2) key(32) crc32(4), big endian. CRC-32 (zlib) over op, key id and key."""
    if len(key) != KEY_LEN:
        raise ValueError("a key is %d bytes" % KEY_LEN)
    body = bytes([OP_OFFER]) + bytes.fromhex(key_id(key)) + key
    return b"\x00" + body + struct.pack(">I", zlib.crc32(body))


def build_query() -> bytes:
    return bytes([0, OP_QUERY])


def build_abort() -> bytes:
    return bytes([0, OP_ABORT])


class Reply:
    def __init__(self, op, status, flags, key_id_, staged_id, last):
        self.op, self.status, self.flags, self.last = op, status, flags, last
        self.key_id = "%04x" % key_id_ if key_id_ else None
        self.staged_id = "%04x" % staged_id if staged_id else None

    has_key = property(lambda s: bool(s.flags & F_HAS_KEY))
    window_open = property(lambda s: bool(s.flags & F_OPEN))
    staged = property(lambda s: bool(s.flags & F_STAGED))
    revoke_armed = property(lambda s: bool(s.flags & F_REVOKE))
    fault = property(lambda s: bool(s.flags & F_FAULT))
    store_was_reset = property(lambda s: bool(s.flags & F_RESET))


def parse_reply(payload: bytes) -> Reply:
    """The screen's answer: 00 op status flags key_id(2) staged_id(2) last. It never contains key bytes."""
    if payload is None or len(payload) != 9 or payload[0] != 0:
        raise ProvisionError("The screen did not answer (is the OpenZoom screen firmware with key support installed?).")
    return Reply(payload[1], payload[2], payload[3], payload[4] << 8 | payload[5], payload[6] << 8 | payload[7], payload[8])


# ---------------------------------------------------------------- protection of the key on the PC

class PlainProtector:
    """No encryption: relies on the file mode (0600). For systems without a better store; refused on Windows unless asked for."""
    tag = 0

    def protect(self, data: bytes) -> bytes:
        return data

    def unprotect(self, blob: bytes) -> bytes:
        return blob


class DpapiProtector:
    """Windows data protection (CryptProtectData) for the current user, through ctypes. Standard library only."""
    tag = 1
    ENTROPY = b"OpenZoom BLE link key v1"

    def __init__(self):
        if not sys.platform.startswith("win"):
            raise ProvisionError("DPAPI exists on Windows only.")
        import ctypes
        from ctypes import wintypes

        class BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        self._ct, self._BLOB = ctypes, BLOB
        self._crypt = ctypes.windll.crypt32
        self._kernel = ctypes.windll.kernel32

    def _call(self, fn, data: bytes) -> bytes:
        ct, B = self._ct, self._BLOB
        buf = ct.create_string_buffer(data, len(data))
        ent = ct.create_string_buffer(self.ENTROPY, len(self.ENTROPY))
        din = B(len(data), ct.cast(buf, ct.POINTER(ct.c_char)))
        eb = B(len(self.ENTROPY), ct.cast(ent, ct.POINTER(ct.c_char)))
        out = B()
        # CRYPTPROTECT_UI_FORBIDDEN = 1
        if not fn(ct.byref(din), None, ct.byref(eb), None, None, 1, ct.byref(out)):
            raise ProvisionError("Windows could not protect or unprotect the key (a different Windows user?).")
        try:
            return ct.string_at(out.pbData, out.cbData)
        finally:
            self._kernel.LocalFree(out.pbData)

    def protect(self, data: bytes) -> bytes:
        return self._call(self._crypt.CryptProtectData, data)

    def unprotect(self, blob: bytes) -> bytes:
        return self._call(self._crypt.CryptUnprotectData, blob)


def default_protector():
    return DpapiProtector() if sys.platform.startswith("win") else PlainProtector()


def default_directory() -> str:
    """Where the key files go. Only a path: nothing is created until a key is saved."""
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "OpenZoom", "keys")


MAGIC = b"OZKP"
FILE_VER = 1


class KeyStore:
    """Two files in one directory: `<name>.key` (the key the screen holds) and `<name>.pending` (offered, not yet confirmed by the
    owner on the keyboard). A failed or abandoned provisioning therefore never costs the working key."""

    def __init__(self, directory=None, protector=None, name="screen"):
        self.dir = directory or default_directory()
        self.prot = protector or default_protector()
        self.active_path = os.path.join(self.dir, name + ".key")
        self.pending_path = os.path.join(self.dir, name + ".pending")

    # -- files
    def _write(self, path: str, key: bytes):
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        blob = MAGIC + bytes([FILE_VER, self.prot.tag]) + bytes.fromhex(key_id(key)) + self.prot.protect(key)
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        os.replace(tmp, path)

    def _read(self, path: str):
        try:
            st = os.stat(path)
        except FileNotFoundError:
            return None
        if not sys.platform.startswith("win") and st.st_mode & 0o077:
            raise ProvisionError("The key file %s is readable by other users; fix its permissions (chmod 600) first." % path)
        with open(path, "rb") as f:
            blob = f.read()
        if len(blob) < 8 or blob[:4] != MAGIC or blob[4] != FILE_VER or blob[5] != self.prot.tag:
            raise ProvisionError("The key file %s is not in the expected format (or was made on another system)." % path)
        key = self.prot.unprotect(blob[8:])
        if len(key) != KEY_LEN or bytes.fromhex(key_id(key)) != blob[6:8]:
            raise ProvisionError("The key file %s is damaged." % path)
        return key

    # -- API
    def load_active(self):
        return self._read(self.active_path)

    def load_pending(self):
        return self._read(self.pending_path)

    def active_id(self):
        k = self.load_active()
        return key_id(k) if k else None

    def save_pending(self, key: bytes):
        self._write(self.pending_path, key)

    def promote_pending(self, expected_id: str):
        """The screen confirmed the pending key: it becomes the active one."""
        k = self.load_pending()
        if k is None or key_id(k) != expected_id:
            raise ProvisionError("There is no pending key with id %s." % expected_id)
        self._write(self.active_path, k)
        self.discard_pending()

    def discard_pending(self):
        try:
            os.unlink(self.pending_path)
        except FileNotFoundError:
            pass

    def delete_active(self):
        """Forget the key on the PC (after the owner revoked it on the keyboard, or to start over)."""
        try:
            os.unlink(self.active_path)
        except FileNotFoundError:
            pass


# ---------------------------------------------------------------- the provisioning conversation

class Provisioner:
    """link: an oza.UsbLink (or anything with request(cmd, payload, timeout) -> payload or None). store: a KeyStore."""

    def __init__(self, link, store: KeyStore, sleep=time.sleep, clock=time.monotonic):
        self.link, self.store, self._sleep, self._clock = link, store, sleep, clock

    def _ask(self, payload: bytes, timeout=1.5) -> Reply:
        try:
            ans = self.link.request(CMD_PROV, payload, timeout)
        except Exception as e:  # the keyboard refusing a frame comes as an OzaError from the link
            raise ProvisionError(
                "The keyboard did not pass the key on. Hold Left+Right Ctrl and Left+Right Shift for 3 seconds, then try again (%s)." % e)
        if ans is None:
            raise ProvisionError("The screen did not answer. It needs the screen firmware with the radio.")
        return parse_reply(ans)

    def status(self) -> Reply:
        return self._ask(build_query())

    def begin(self) -> str:
        """Makes a new key and sends it once. -> its id, which the screen now shows as NEW KEY xxxx: the owner compares them."""
        key = new_key()
        kid = key_id(key)
        self.store.save_pending(key)
        try:
            r = self._ask(build_offer(key))
        except ProvisionError:
            self.store.discard_pending()
            raise
        if r.status != S_OK or not r.staged or r.staged_id != kid:
            self.store.discard_pending()
            raise ProvisionError(STATUS_TEXT.get(r.status, "unknown status %d" % r.status) if r.status != S_OK else
                                 "The screen shows a different key id (%s) from the one sent (%s): someone else sent a key. Do not confirm." % (r.staged_id, kid))
        return kid

    def wait_commit(self, timeout: float = 60.0, poll: float = 1.0) -> str:
        """Waits for the owner's second hold of the chord. Returns the id of the new active key, or raises ProvisionError."""
        pend = self.store.load_pending()
        if pend is None:
            raise ProvisionError("Nothing is waiting for confirmation.")
        kid = key_id(pend)
        end = self._clock() + timeout
        while True:
            try:
                r = self.status()
            except ProvisionError:                   # one lost answer: the screen may hold the new key all the same, so go on asking
                if self._clock() >= end:
                    raise
                self._sleep(poll)
                continue
            if r.fault:
                self.store.discard_pending()
                raise ProvisionError("The screen's key store reports a fault; the key was not saved.")
            if r.has_key and r.key_id == kid:
                self.store.promote_pending(kid)
                return kid
            if not r.staged and r.last in (3, 4):
                self.store.discard_pending()
                raise ProvisionError("Not confirmed: " + LAST_TEXT[r.last] + ".")
            if self._clock() >= end:
                self.abort()
                raise ProvisionError("Not confirmed within %d seconds. Start again." % timeout)
            self._sleep(poll)

    def abort(self):
        """Drops a staged key on the screen (harmless, any program may do this) and the pending key on the PC."""
        try:
            self._ask(build_abort())
        except ProvisionError:
            pass
        self.store.discard_pending()


CHORD = "Left Ctrl + Right Ctrl + Left Shift + Right Shift"


def pair_over_cable(link, store, say=lambda text: None, sleep=time.sleep, clock=time.monotonic) -> str:
    """The whole pairing: waits for the one hold of the keys on the keyboard, sends a new key. -> its id."""
    pair = Provisioner(link, store, sleep, clock)
    say("Hold %s on the keyboard for 3 seconds." % CHORD)
    end = clock() + 60
    while not pair.status().window_open:
        if clock() > end:
            raise ProvisionError("The keys were not seen. Try again.")
        sleep(0.5)
    say("Sending the key...")
    pair.begin()
    return pair.wait_commit()
