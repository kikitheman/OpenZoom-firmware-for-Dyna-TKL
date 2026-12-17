"""Wireless link to the screen module: frame format, authentication and chunking (pure Python, stdlib only).

STATUS: designed and unit-tested on the PC only. The radio side does not exist yet: the screen firmware does not start
the Bluetooth radio, so nothing in this file talks to a device. Design and reasons: docs/screen-bluetooth.md.
The C twin is firmware/screen/app/wireless_auth.h; pc-app/tests/test_wireless_proto.py proves both agree byte for byte.

Crypto: HMAC-SHA-256 from the standard library (hmac, hashlib) is the reference for everything; the keystream is
HMAC-SHA-256 in counter mode, the tag is HMAC-SHA-256 cut to 8 bytes (encrypt, then MAC). No other primitive.

Frames (numbers big endian), one per radio write or notification, at most MAX_FRAME (244) bytes:
  HELLO  device -> host  01 version nd(8)              nd = device nonce, unique for every connection
  OPEN   host -> device  02 nh(8) tag(8)               tag = HMAC(K, "OZW1 open"   | nd | nh)[:8]
  OPENED device -> host  03 tag(8)                     tag = HMAC(K, "OZW1 opened" | nd | nh)[:8]
  DATA   both ways       10 flags ctr(4) body tag(8)   flags bit 0 first fragment, bit 1 last fragment
A message is cmd(1) + payload: the bytes the keyboard link carries between "A5" and the checksum, so the screen
firmware's frame handler is reused unchanged and so is every existing PC function that takes a link object.
"""
import hashlib
import hmac
import os
import struct
from abc import ABC, abstractmethod

VERSION = 1
KEY_LEN = 32
NONCE_LEN = 8
TAG_LEN = 8
MAX_FRAME = 244                          # an ATT write at MTU 247 (the stock firmware negotiates up to 251)
DATA_HDR = 6                             # type, flags, counter(4)
MAX_BODY = MAX_FRAME - DATA_HDR - TAG_LEN   # 230 bytes of message per fragment
MAX_MESSAGE = 512                        # the largest A5 payload the screen accepts (+ the command byte fits)

T_HELLO, T_OPEN, T_OPENED, T_DATA = 0x01, 0x02, 0x03, 0x10
F_FIRST, F_LAST = 0x01, 0x02
DIR_HOST, DIR_DEVICE = 0x48, 0x44        # 'H', 'D': in every tag and keystream block, so a frame cannot be reflected

# GATT names of the planned service ("OZW1" "open" "zoom" in ASCII). Proposed, not yet in any firmware.
SERVICE_UUID = "4f5a5731-6f70-656e-7a6f-6f6d00000000"
COMMAND_UUID = "4f5a5731-6f70-656e-7a6f-6f6d00000001"   # host -> device: write (with response)
NOTIFY_UUID = "4f5a5731-6f70-656e-7a6f-6f6d00000002"    # device -> host: notify

MAX_BAD = 3                              # failed frames per connection before the device disconnects


class WirelessError(Exception):
    """Base class: a frame was refused. The message says why; the numeric code matches the C header."""
    code = 0


class BadLength(WirelessError):
    code = -1


class BadType(WirelessError):
    code = -2


class BadState(WirelessError):
    code = -3


class BadTag(WirelessError):
    code = -4


class Replay(WirelessError):
    code = -5


class BadFragment(WirelessError):
    code = -6


class TooBig(WirelessError):
    code = -7


# ---------------------------------------------------------------- primitives

def _hmac(key: bytes, *parts: bytes) -> bytes:
    m = hmac.new(key, digestmod=hashlib.sha256)
    for p in parts:
        m.update(p)
    return m.digest()


def new_key() -> bytes:
    """A fresh long-term key (32 random bytes). It is given to the screen only over the wired path."""
    return os.urandom(KEY_LEN)


def new_nonce() -> bytes:
    return os.urandom(NONCE_LEN)


def open_tag(key: bytes, nd: bytes, nh: bytes) -> bytes:
    return _hmac(key, b"OZW1 open", nd, nh)[:TAG_LEN]


def opened_tag(key: bytes, nd: bytes, nh: bytes) -> bytes:
    return _hmac(key, b"OZW1 opened", nd, nh)[:TAG_LEN]


def session_keys(key: bytes, nd: bytes, nh: bytes):
    """-> (k_mac, k_enc), 32 bytes each."""
    return _hmac(key, b"OZW1 mac", nd, nh), _hmac(key, b"OZW1 enc", nd, nh)


def keystream(k_enc: bytes, direction: int, ctr: int, n: int) -> bytes:
    out = bytearray()
    for blk in range((n + 31) // 32):
        out += _hmac(k_enc, bytes([direction]) + struct.pack(">IB", ctr, blk))
    return bytes(out[:n])


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def data_tag(k_mac: bytes, direction: int, header: bytes, cipher: bytes) -> bytes:
    return _hmac(k_mac, bytes([direction]), header, cipher)[:TAG_LEN]


def seal_fragment(k_mac: bytes, k_enc: bytes, direction: int, ctr: int, flags: int, body: bytes) -> bytes:
    """One DATA frame: header, encrypted body, tag."""
    if not 1 <= len(body) <= MAX_BODY:
        raise ValueError("body must be 1 to %d bytes" % MAX_BODY)
    header = struct.pack(">BBI", T_DATA, flags, ctr)
    cipher = _xor(body, keystream(k_enc, direction, ctr, len(body)))
    return header + cipher + data_tag(k_mac, direction, header, cipher)


# ---------------------------------------------------------------- sessions

class Session:
    """Keys and counters of one open connection (either end). tx_ctr is the last counter used."""

    def __init__(self, k_mac: bytes, k_enc: bytes, tx_dir: int):
        self.k_mac, self.k_enc = k_mac, k_enc
        self.tx_dir = tx_dir
        self.rx_dir = DIR_DEVICE if tx_dir == DIR_HOST else DIR_HOST
        self.tx_ctr = 0
        self.rx_ctr = 0
        self._asm = None            # the message being assembled: [bytes, last counter]
        self.bad = 0

    def seal(self, message: bytes):
        """-> list of DATA frames carrying message (cmd + payload), one per radio write."""
        if not 1 <= len(message) <= MAX_MESSAGE:
            raise ValueError("message must be 1 to %d bytes" % MAX_MESSAGE)
        frames = []
        for off in range(0, len(message), MAX_BODY):
            part = message[off:off + MAX_BODY]
            flags = (F_FIRST if off == 0 else 0) | (F_LAST if off + MAX_BODY >= len(message) else 0)
            self.tx_ctr += 1
            frames.append(seal_fragment(self.k_mac, self.k_enc, self.tx_dir, self.tx_ctr, flags, part))
        return frames

    def receive(self, frame: bytes):
        """Checks one DATA frame. -> the whole message when this was its last fragment, else None.
        Raises WirelessError (same decisions as ozw_rx in C, including the order of the checks)."""
        try:
            return self._receive(frame)
        except BadLength:
            self.bad += 1
            self._asm = None
            raise
        except BadType:
            self.bad += 1
            self._asm = None
            raise
        except BadTag:
            self.bad += 1
            self._asm = None
            raise
        except (Replay, BadFragment, TooBig):
            self._asm = None
            raise

    def _receive(self, f: bytes):
        if len(f) < DATA_HDR + TAG_LEN + 1 or len(f) > MAX_FRAME:
            raise BadLength("frame length %d" % len(f))
        if f[0] != T_DATA or f[1] & ~(F_FIRST | F_LAST):
            raise BadType("not a DATA frame")
        blen = len(f) - DATA_HDR - TAG_LEN
        cipher = f[DATA_HDR:DATA_HDR + blen]
        if not hmac.compare_digest(data_tag(self.k_mac, self.rx_dir, f[:DATA_HDR], cipher), f[-TAG_LEN:]):
            raise BadTag("tag does not match")
        ctr = struct.unpack_from(">I", f, 2)[0]
        if ctr <= self.rx_ctr:
            raise Replay("counter %d is not above %d" % (ctr, self.rx_ctr))
        self.rx_ctr = ctr
        if f[1] & F_FIRST:
            self._asm = [b"", ctr - 1]
        elif self._asm is None or ctr != self._asm[1] + 1:
            self._asm = None
            raise BadFragment("fragment out of order")
        plain = _xor(cipher, keystream(self.k_enc, self.rx_dir, ctr, blen))
        if len(self._asm[0]) + blen > MAX_MESSAGE:
            self._asm = None
            raise TooBig("message too long")
        self._asm[0] += plain
        self._asm[1] = ctr
        if f[1] & F_LAST:
            msg, self._asm = self._asm[0], None
            return msg
        return None


class Host:
    """The PC end of the handshake. Usage: h = Host(key); open_frame = h.on_hello(hello_frame);
    h.on_opened(frame) -> Session (raises BadTag if the device does not hold the key)."""

    def __init__(self, key: bytes, nonce: bytes = None):
        if len(key) != KEY_LEN:
            raise ValueError("key must be %d bytes" % KEY_LEN)
        self.key = key
        self.nh = nonce if nonce is not None else new_nonce()
        self.nd = None

    def on_hello(self, frame: bytes) -> bytes:
        if len(frame) != 2 + NONCE_LEN:
            raise BadLength("HELLO length")
        if frame[0] != T_HELLO or frame[1] != VERSION:
            raise BadType("not a HELLO of version %d" % VERSION)
        self.nd = bytes(frame[2:])
        return bytes([T_OPEN]) + self.nh + open_tag(self.key, self.nd, self.nh)

    def on_opened(self, frame: bytes) -> Session:
        if self.nd is None:
            raise BadState("no HELLO yet")
        if len(frame) != 1 + TAG_LEN:
            raise BadLength("OPENED length")
        if frame[0] != T_OPENED:
            raise BadType("not an OPENED frame")
        if not hmac.compare_digest(opened_tag(self.key, self.nd, self.nh), bytes(frame[1:])):
            raise BadTag("the device does not hold this key")
        return Session(*session_keys(self.key, self.nd, self.nh), tx_dir=DIR_HOST)


class Device:
    """Reference model of the screen end (what wireless_auth.h does in C); used by the tests and a future simulator."""

    def __init__(self, key: bytes, nonce: bytes):
        self.key, self.nd = key, nonce
        self.session = None
        self.bad = 0

    def hello(self) -> bytes:
        return bytes([T_HELLO, VERSION]) + self.nd

    def on_open(self, frame: bytes) -> bytes:
        try:
            if len(frame) != 1 + NONCE_LEN + TAG_LEN:
                raise BadLength("OPEN length")
            if frame[0] != T_OPEN:
                raise BadType("not an OPEN frame")
            if self.session is not None:
                raise BadState("already open")
            nh = bytes(frame[1:1 + NONCE_LEN])
            if not hmac.compare_digest(open_tag(self.key, self.nd, nh), bytes(frame[1 + NONCE_LEN:])):
                raise BadTag("wrong key")
        except WirelessError:
            self.bad += 1
            raise
        self.session = Session(*session_keys(self.key, self.nd, nh), tx_dir=DIR_DEVICE)
        self.bad = 0
        return bytes([T_OPENED]) + opened_tag(self.key, self.nd, nh)

    def on_data(self, frame: bytes):
        if self.session is None:
            self.bad += 1
            raise BadState("no open session")
        before = self.session.bad
        try:
            return self.session.receive(frame)
        finally:
            self.bad += self.session.bad - before


# ---------------------------------------------------------------- what may arrive by radio

def command_allowed(message: bytes) -> bool:
    """Same rule as ozw_cmd_allowed in C. The keyboard's own frames (0x32 power, 0x35 status), the link speed (0x64),
    the clock and RAM self-tests (0x78 00 F7, F6, FB, FC, FD) and every unknown command are refused."""
    if not message:
        return False
    cmd = message[0]
    if cmd == 0x78:
        if len(message) < 3:
            return False
        sub = message[2]
        return sub <= 0x07 or sub in (0xFE, 0xFF, 0xFA, 0xF9, 0xF8)
    return (cmd in (0x38, 0x39, 0x79, 0xFB) or 0x60 <= cmd <= 0x63 or 0x70 <= cmd <= 0x77 or 0x7A <= cmd <= 0x7C)


# ---------------------------------------------------------------- the keyboard link's frames

def split_a5(frame: bytes):
    """A5 | cmd | len(2) | payload | checksum -> (cmd, payload). Same checks as the screen firmware (0xFF = wildcard)."""
    if len(frame) < 5 or frame[0] != 0xA5:
        raise ValueError("not an A5 frame")
    n = frame[2] << 8 | frame[3]
    if len(frame) != 5 + n:
        raise ValueError("A5 frame length does not match")
    if frame[-1] not in (0xFF, (sum(frame[1:-1]) & 0xFF) ^ 0xFF):
        raise ValueError("A5 checksum")
    return frame[1], bytes(frame[4:4 + n])


def join_a5(cmd: int, payload: bytes) -> bytes:
    """(cmd, payload) -> A5 frame (the same as weather.screen_frame)."""
    body = bytes([cmd]) + len(payload).to_bytes(2, "big") + payload
    return b"\xa5" + body + bytes([(sum(body) & 0xFF) ^ 0xFF])


# ---------------------------------------------------------------- the link interface

class ScreenLink(ABC):
    """What the PC code needs from a way of reaching the screen. oza.UsbLink already has this shape; a wireless link
    (not written) would implement it with Session.seal / Session.receive over bleak, so every function that takes a
    link (uploads, brightness, notifications, cover art, time) works unchanged over either path.
    send takes an A5 frame (as built by weather.screen_frame); wait and request return the payload of the screen's answer."""

    @abstractmethod
    def send(self, frame: bytes):
        ...

    @abstractmethod
    def wait(self, cmd: int, timeout: float = 1.2, accept=None):
        ...

    @abstractmethod
    def request(self, cmd: int, payload: bytes, timeout: float = 1.2):
        ...


# ---------------------------------------------------------------- upload chunking for the radio

def upload_chunk_size(max_frame: int = MAX_FRAME) -> int:
    """Data bytes per upload write (command 0x61: cmd, 00, offset(4), data) that fit one radio write, a multiple of 8
    (the firmware needs 8-byte aligned offsets). 224 at 244 bytes."""
    room = max_frame - DATA_HDR - TAG_LEN - 1 - 1 - 4
    return room // 8 * 8
