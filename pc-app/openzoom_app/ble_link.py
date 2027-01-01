"""Authenticated Bluetooth link to the screen module (step 1: standalone, async, bleak).

STATUS: tested on the PC against the firmware's C code (pc-app/tests/test_ble_link.py runs firmware/screen/ble_beacon/test/oz_auth_host
as the device) and with a fake transport. NOT run against the real radio by the author. Design: docs/screen-bluetooth.md 5 and 8.10.

Layers (the same as firmware/screen/ble_beacon/oz_auth.h):
  ATT     one write to the RX characteristic or one notification of the TX characteristic = one CHUNK of at most 20 bytes (MTU 23).
  CHUNK   a frame (at most 244 bytes) is cut into chunks: first  80 | frame length | up to 18 bytes
                                                         next   seq (1, 2, ...) | up to 19 bytes
  FRAME   wireless_proto.py: HELLO, OPEN, OPENED, DATA (HMAC-SHA-256 tags, counters, fragments of a message).
  MESSAGE cmd(1) + payload, as on the keyboard link between "A5" and the checksum. Results: A0 | cmd | status | data.
"""
import asyncio
import time
import zlib
from abc import ABC, abstractmethod

from . import wireless_proto as P

SERVICE_UUID = "4f5a0001-6f70-656e-7a6f-6f6d5f626c65"
RX_UUID = "4f5a0002-6f70-656e-7a6f-6f6d5f626c65"   # host -> device: write (with or without response)
TX_UUID = "4f5a0003-6f70-656e-7a6f-6f6d5f626c65"   # device -> host: notify
DEFAULT_NAME = "OpenZoom-test"

CHUNK = 20                  # bytes per ATT write at MTU 23
RES = 0xA0                  # first byte of a result message
C_TIME, C_TOAST, C_PING, C_VERSION = 0x38, 0x72, 0xE0, 0xE1
C_CONNPARAMS, C_DATALEN, C_PHY, C_STATS = 0xE3, 0xE4, 0xE5, 0xE6   # link-speed experiments of the test image (docs 8.14)
CHUNK_MAX = 244                                                    # ATT MTU 247 - 3
S_OK, S_ARGS, S_REFUSED = 0, 1, 2


class LinkError(Exception):
    pass


class ChunkError(LinkError):
    pass


# ---------------------------------------------------------------- chunk layer

def frame_to_chunks(frame: bytes, chunk: int = CHUNK):
    """One frame -> list of chunks (each at most `chunk` bytes)."""
    if not 1 <= len(frame) <= P.MAX_FRAME:
        raise ValueError("frame must be 1 to %d bytes" % P.MAX_FRAME)
    first = chunk - 2
    out = [bytes([0x80, len(frame)]) + frame[:first]]
    seq, pos = 1, first
    while pos < len(frame):
        out.append(bytes([seq]) + frame[pos:pos + chunk - 1])
        pos += chunk - 1
        seq += 1
    return out


class Reassembler:
    """Chunks -> frames, the same rules as oza_chunk in C."""

    def __init__(self):
        self.buf = None
        self.want = 0
        self.seq = 0

    def feed(self, c: bytes):
        """-> a complete frame, or None. Raises ChunkError (the frame in progress is dropped)."""
        if not c:
            raise ChunkError("empty chunk")
        if c[0] & 0x80:
            if c[0] != 0x80 or len(c) < 2 or not 1 <= c[1] <= P.MAX_FRAME:
                self.buf = None
                raise ChunkError("bad first chunk")
            self.want, self.seq, self.buf, data = c[1], 0, bytearray(), c[2:]
        else:
            if self.buf is None or c[0] != self.seq + 1:
                self.buf = None
                raise ChunkError("chunk out of order")
            self.seq, data = c[0], c[1:]
        self.buf += data
        if len(self.buf) > self.want:
            self.buf = None
            raise ChunkError("more data than announced")
        if len(self.buf) == self.want:
            f, self.buf = bytes(self.buf), None
            return f
        return None


# ---------------------------------------------------------------- transports

class Transport(ABC):
    """What BleLink needs: write one chunk to RX, and a callback for every TX notification."""

    on_chunk = None          # set by BleLink: callable(bytes)
    max_chunk = CHUNK        # what one write may carry

    @abstractmethod
    async def write(self, data: bytes, response: bool = False):
        ...

    async def close(self):
        pass


class BleakTransport(Transport):
    """The real radio through bleak (Windows: WinRT). Connects by device name (or address)."""

    def __init__(self, name: str = DEFAULT_NAME, address: str = None, scan_time: float = 8.0):
        self.name, self.address, self.scan_time = name, address, scan_time
        self.client = None
        self.rssi = None

    async def connect(self):
        from bleak import BleakClient, BleakScanner
        dev = None
        if self.address:
            dev = self.address
        else:
            def ours(d, adv):
                if (adv.local_name or d.name) != self.name:
                    return False
                self.rssi = adv.rssi
                return True
            dev = await BleakScanner.find_device_by_filter(ours, timeout=self.scan_time)    # stops at the first sighting
            if dev is None:
                raise LinkError("device %r not found in %.0f s" % (self.name, self.scan_time))
        self.client = BleakClient(dev)
        await self.client.connect()
        svc = self.client.services.get_service(SERVICE_UUID)
        if svc is None:
            raise LinkError("service %s not found" % SERVICE_UUID)
        await self.client.start_notify(TX_UUID, lambda _h, data: self.on_chunk and self.on_chunk(bytes(data)))

    async def write(self, data: bytes, response: bool = False):
        await self.client.write_gatt_char(RX_UUID, data, response=response)

    @property
    def mtu(self):
        return getattr(self.client, "mtu_size", 23)

    @property
    def max_chunk(self):
        """Largest write without response that the stack accepts (bleak: the characteristic's max_write_without_response_size)."""
        try:
            ch = self.client.services.get_characteristic(RX_UUID)
            n = getattr(ch, "max_write_without_response_size", None)
            if n:
                return int(n)
        except Exception:
            pass
        return max(20, self.mtu - 3)

    async def close(self):
        if self.client is not None and self.client.is_connected:
            await self.client.disconnect()


# ---------------------------------------------------------------- the link

def load_key(path: str) -> bytes:
    with open(path, "rb") as f:
        key = f.read()
    if len(key) != P.KEY_LEN:
        raise LinkError("key file must hold exactly %d bytes" % P.KEY_LEN)
    return key


def key_id(key: bytes) -> str:
    """16-bit id of a key (shown on the screen and printed by the probe; says nothing useful about the key)."""
    return P._hmac(key, b"OZW1 keyid")[:2].hex()


class BleLink:
    """Usage:  link = BleLink(transport, key); await link.open(); status, data = await link.request(C_PING, b"...")."""

    def __init__(self, transport: Transport, key: bytes, chunk_delay: float = 0.0, frame_delay: float = 0.05, chunk_cap: int = CHUNK_MAX):
        self.t = transport
        self.key = key
        self.chunk_delay, self.frame_delay = chunk_delay, frame_delay
        self.chunk = CHUNK            # chunk size in use: 20 until negotiated
        self.chunk_cap = chunk_cap    # the user's upper limit (probe --mtu)
        self.fifo = 1024              # the device's receive buffer in bytes (from GET_VERSION)
        self.session = None
        self._host = P.Host(key)
        self._re = Reassembler()
        self._frames = None
        self._messages = None
        self.errors = []
        self.chunks_tx = self.chunks_rx = 0
        transport.on_chunk = self._on_chunk

    # -- receive path (called by the transport, possibly from another thread: hand over to the loop)
    def _bind(self):
        if self._frames is not None:
            return
        self._loop = asyncio.get_running_loop()
        self._frames = asyncio.Queue()
        self._messages = asyncio.Queue()

    def _on_chunk(self, c: bytes):
        self._loop.call_soon_threadsafe(self._chunk, c)

    def _chunk(self, c: bytes):
        self.chunks_rx += 1
        try:
            f = self._re.feed(c)
        except ChunkError as e:
            self.errors.append(str(e))
            return
        if f is None:
            return
        if self.session is None:
            self._frames.put_nowait(f)
            return
        try:
            m = self.session.receive(f)
        except P.WirelessError as e:
            self.errors.append("%s: %s" % (type(e).__name__, e))
            return
        if m is not None:
            self._messages.put_nowait(m)

    async def _send_frame(self, frame: bytes, response: bool = False):
        for c in frame_to_chunks(frame, self.chunk):
            await self.t.write(c, response)
            self.chunks_tx += 1
            if self.chunk_delay:
                await asyncio.sleep(self.chunk_delay)

    async def connect(self, timeout: float = 8.0):
        """Connects the transport (BleakTransport) and opens the session. The HELLO arrives as soon as notifications are on, so the queues
        are made first."""
        self._bind()
        await self.t.connect()
        return await self.open(timeout)

    async def open(self, timeout: float = 8.0):
        self._have = {}            # what the screen was given in this connection (update)
        """Handshake. The device sends HELLO when notifications are on (BleakTransport does that when it connects)."""
        self._bind()
        hello = await asyncio.wait_for(self._frames.get(), timeout)
        open_frame = self._host.on_hello(hello)
        await self._send_frame(open_frame, response=True)
        opened = await asyncio.wait_for(self._frames.get(), timeout)
        self.session = self._host.on_opened(opened)       # raises BadTag when the device does not hold the key
        return self

    @property
    def max_body(self) -> int:
        """Message bytes per DATA frame: 230 at the small chunk; with big chunks the frame is kept inside ONE chunk (frame + 2 header bytes)."""
        return P.MAX_BODY if self.chunk < 100 else min(P.MAX_BODY, self.chunk - 2 - P.DATA_HDR - P.TAG_LEN)

    def _seal(self, message: bytes):
        """Like Session.seal, with the body size of this link (same counters, same tags)."""
        s = self.session
        if not 1 <= len(message) <= P.MAX_MESSAGE:
            raise ValueError("message must be 1 to %d bytes" % P.MAX_MESSAGE)
        mb, frames = self.max_body, []
        for off in range(0, len(message), mb):
            flags = (P.F_FIRST if off == 0 else 0) | (P.F_LAST if off + mb >= len(message) else 0)
            s.tx_ctr += 1
            frames.append(P.seal_fragment(s.k_mac, s.k_enc, s.tx_dir, s.tx_ctr, flags, message[off:off + mb]))
        return frames

    async def send_message(self, message: bytes):
        if self.session is None:
            raise LinkError("session not open")
        for i, f in enumerate(self._seal(message)):
            if i:
                await asyncio.sleep(self.frame_delay)
            await self._send_frame(f)

    async def negotiate(self):
        """After the handshake: asks the device for its chunk size (ATT MTU - 3) and receive buffer, and uses the smaller of that, what the
        stack can write, and the user's cap. -> the version dict."""
        v = await self.version()
        self.chunk = max(CHUNK, min(v["chunk"], getattr(self.t, "max_chunk", CHUNK), self.chunk_cap, CHUNK_MAX))
        self.fifo = v.get("fifo", 1024)
        return v

    async def update(self, message: bytes, key: bytes = None, every: float = 0.0, stream: bool = False) -> bool:
        """Idempotent send of a state message (cmd + payload): nothing goes out if the screen already has these bytes, or
        if the last change of this key is younger than `every` seconds (weather: 3600). key: what the message replaces
        (default: the command byte). -> True if it was sent."""
        key = message[:1] if key is None else key
        old = self._have.get(key)
        now = time.monotonic()
        if old and (old[0] == message or now - old[1] < every):
            return False
        if stream:
            await self.send_message(message)
        else:
            status, _ = await self.request(message[0], message[1:])
            if status:
                return False
        self._have[key] = (bytes(message), now)
        return True

    async def upload_theme(self, image: bytes, progress=None):
        """An OZA1 theme image, in blocks of 448 bytes with one answer each (oza.py's upload, over the radio)."""
        async def cmd(c, payload):
            st, data = await self.request(c, b"\0" + payload, timeout=8.0)
            if st or len(data) < 5:
                raise LinkError("the screen refused the upload (%d)" % st)
            return data[0], int.from_bytes(data[1:5], "little")

        total = len(image)
        data = b"\xff\xff\xff\xff" + image[4:]          # the screen writes the magic last
        status, _ = await cmd(0x60, total.to_bytes(4, "little") + b"\x01")
        if status == 1 and total > 0x40000 - 8:
            raise LinkError("this theme needs newer screen firmware: before 2026-12-18 the screen kept only 256 KB")
        if status:
            raise LinkError("upload not started (%d)" % status)
        at = 0
        while at < total:
            status, value = await cmd(0x61, at.to_bytes(4, "little") + data[at:at + 448])
            if status not in (0, 2) or (status == 0 and value <= at):
                raise LinkError("write at %d failed (%d)" % (at, status))
            at = value
            if progress:
                progress(at / total)
        status, _ = await cmd(0x62, total.to_bytes(4, "little") + zlib.crc32(image[4:]).to_bytes(4, "little"))
        if status:
            raise LinkError("the screen did not accept the theme (%d)" % status)

    async def next_message(self, timeout: float = 3.0) -> bytes:
        return await asyncio.wait_for(self._messages.get(), timeout)

    async def request(self, cmd: int, payload: bytes = b"", timeout: float = 3.0):
        """Sends cmd + payload, waits for the result A0 | cmd | status | data. -> (status, data)."""
        while not self._messages.empty():                 # an answer that came after its question was given up is not the one to this
            self._messages.get_nowait()
        await self.send_message(bytes([cmd]) + payload)
        while True:
            m = await self.next_message(timeout)
            if len(m) >= 3 and m[0] == RES and m[1] == cmd:
                return m[2], m[3:]

    # -- the commands of step 1
    async def ping(self, payload: bytes = b""):
        st, d = await self.request(C_PING, payload)
        if st != S_OK or len(d) != 3 or int.from_bytes(d[:2], "big") != len(payload) or d[2] != sum(payload) & 0xFF:
            raise LinkError("bad ping answer %r (status %d)" % (d, st))
        return d

    async def version(self):
        st, d = await self.request(C_VERSION)
        if st != S_OK or len(d) < 9:
            raise LinkError("bad version answer")
        v = {"proto": d[0], "tag": d[1:6].decode("ascii", "replace"), "max_message": int.from_bytes(d[6:8], "big"), "chunk": d[8]}
        if len(d) >= 11:
            v["fifo"] = int.from_bytes(d[9:11], "big")
        return v

    async def set_time(self, dt=None):
        from .screentime import time_payload
        import datetime
        st, _ = await self.request(C_TIME, time_payload(dt or datetime.datetime.now()))
        return st

    async def toast(self, text: str, seconds: int = 4):
        st, _ = await self.request(C_TOAST, bytes([0, seconds]) + text.encode("ascii", "replace")[:20])
        return st

    async def blob(self, total: int = 4096, piece: int = 200, window: int = 1):
        """Sends `total` bytes as PING messages of `piece` bytes; each is acknowledged with its length and byte sum. `window` messages may be
        in flight at once (limited by the device's receive buffer). -> seconds taken."""
        piece = max(1, min(piece, P.MAX_MESSAGE - 1))
        frames_per_msg = -(-(piece + 1) // self.max_body)
        per_msg = piece + 1 + frames_per_msg * (P.DATA_HDR + P.TAG_LEN) + 4 * (-(-(piece + 20) // max(self.chunk - 1, 1)))
        w = max(1, min(window, self.fifo // per_msg))
        t0 = time.perf_counter()
        sent, pend = 0, []
        async def one():
            want = pend.pop(0)
            while True:
                m = await self.next_message(5.0)
                if len(m) >= 3 and m[0] == RES and m[1] == C_PING:
                    break
            if m[2] != S_OK or int.from_bytes(m[3:5], "big") != len(want) or m[5] != sum(want) & 0xFF:
                raise LinkError("bad ping answer in the blob")
        while sent < total:
            n = min(piece, total - sent)
            data = bytes((sent + i) * 7 & 0xFF for i in range(n))
            while len(pend) >= w:
                await one()
            pend.append(data)
            await self.send_message(bytes([C_PING]) + data)
            sent += n
        while pend:
            await one()
        self.window_used = w
        return time.perf_counter() - t0

    # -- link-speed experiments of the test image (the device only records the request, the outcome is in stats())
    async def stats(self):
        st, d = await self.request(C_STATS)
        if st != S_OK or len(d) < 30:
            raise LinkError("bad stats answer")
        w = [int.from_bytes(d[i:i + 2], "big") for i in range(0, 30, 2)]
        return {"interval_ms": w[0] * 1.25, "latency": w[1], "timeout_ms": w[2] * 10, "att_mtu": w[3], "dle_tx": w[4], "dle_rx": w[5],
                "phy_tx": w[6] >> 8, "phy_rx": w[6] & 255, "l2cap_result": w[7] >> 8, "l2cap_sent": w[7] & 255, "stack_used": w[8],
                "dle_time_tx": w[9], "dle_time_rx": w[10], "fifo_peak": w[11], "crypto_avg_us": w[12], "crypto_max_us": w[13],
                "fifo_drops": w[14]}

    async def conn_params(self, min_ms: float, max_ms: float, latency: int = 0, timeout_ms: int = 4000):
        pl = b"".join(int(v).to_bytes(2, "big") for v in (round(min_ms / 1.25), round(max_ms / 1.25), latency, timeout_ms // 10))
        st, _ = await self.request(C_CONNPARAMS, pl)
        return st

    async def data_len(self, octets: int = 251, time_us: int = 2120):
        st, _ = await self.request(C_DATALEN, octets.to_bytes(2, "big") + time_us.to_bytes(2, "big"))
        return st

    async def phy(self, mask: int = 2):
        st, _ = await self.request(C_PHY, bytes([mask]))
        return st

    async def close(self):
        await self.t.close()
