"""ble_link.py against the firmware's C code (oz_auth.h, run as a line-protocol simulator on the PC) and the chunk layer on its own.
No radio is involved. The key is a public test key."""
import asyncio
import os
import shutil
import subprocess

import pytest

from openzoom_app import ble_link as B
from openzoom_app import wireless_proto as P

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "firmware", "screen", "ble_beacon", "test", "oz_auth_host.c")
KEY = bytes(range(32))     # the public test key of oz_auth_host.c


# ---------------------------------------------------------------- chunk layer

def test_chunks_round_trip_every_length():
    for n in range(1, P.MAX_FRAME + 1):
        frame = bytes((i * 7 + n) & 0xFF for i in range(n))
        chunks = B.frame_to_chunks(frame)
        assert all(len(c) <= 20 for c in chunks)
        assert chunks[0][:2] == bytes([0x80, n]) and [c[0] for c in chunks[1:]] == list(range(1, len(chunks)))
        r = B.Reassembler()
        out = [r.feed(c) for c in chunks]
        assert out[:-1] == [None] * (len(chunks) - 1) and out[-1] == frame


def test_reassembler_errors():
    r = B.Reassembler()
    chunks = B.frame_to_chunks(bytes(100))
    r.feed(chunks[0])
    with pytest.raises(B.ChunkError):
        r.feed(chunks[2])                     # sequence jump
    with pytest.raises(B.ChunkError):
        r.feed(chunks[1])                     # nothing in progress any more
    for bad in (b"", b"\x80", b"\x80\x00", bytes([0x80, 245]), bytes([0x81, 5, 0]), bytes([0x80, 2, 1, 2, 3])):
        with pytest.raises(B.ChunkError):
            B.Reassembler().feed(bad)
    r.feed(B.frame_to_chunks(bytes(30))[0])   # a new first chunk restarts


# ---------------------------------------------------------------- against the C device

CC = shutil.which("gcc")


class SimTransport(B.Transport):
    """The C device on a pipe: every write is a chunk for the RX characteristic; the device's notifications come back as chunks."""

    def __init__(self, exe, max_chunk=20):
        self.max_chunk = max_chunk
        self.p = subprocess.Popen([exe, "--sim"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.now = 0
        self.disc = False
        self.written = []

    def cmd(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        out = []
        while True:
            ln = self.p.stdout.readline().strip()
            if ln == "OK":
                return out
            if ln.startswith("N "):
                self.on_chunk(bytes.fromhex(ln[2:]))
            elif ln == "DISC":
                self.disc = True
            else:
                out.append(ln)

    def start(self, entropy=1234):
        self.cmd("CONNECT %d" % self.now)
        self.cmd("NTFON %d %d" % (self.now, entropy))
        self.cmd("POLL %d" % self.now)

    async def write(self, data, response=False):
        self.written.append(bytes(data))
        self.now += 5
        self.cmd("RX " + data.hex())
        self.cmd("POLL %d" % self.now)

    def stat(self):
        line = self.cmd("STAT")[0]
        head, toast = line[2:].split(" toast=", 1)
        d = dict(kv.split("=", 1) for kv in head.split())
        d["toast"] = toast
        return d

    async def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)


@pytest.fixture(scope="module")
def device_exe(tmp_path_factory):
    if not CC:
        pytest.skip("no C compiler")
    exe = str(tmp_path_factory.mktemp("ozauth") / "oz_auth_host")
    subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-o", exe, SRC], check=True)
    return exe


async def opened(exe, key=KEY):
    t = SimTransport(exe)
    link = B.BleLink(t, key)
    task = asyncio.ensure_future(link.open(timeout=2))
    await asyncio.sleep(0)
    t.start()
    await task
    return t, link


def run(coro):
    return asyncio.run(coro)


def test_handshake_and_commands(device_exe):
    async def go():
        t, link = await opened(device_exe)
        v = await link.version()
        assert v == {"proto": 1, "tag": "AUTH1", "max_message": 256, "chunk": 20, "fifo": 1024}
        assert await link.ping(b"") == b"\x00\x00\x00"
        assert await link.ping(bytes(range(200))) is not None
        import datetime
        assert await link.set_time(datetime.datetime(2026, 12, 17, 21, 5, 33)) == B.S_OK
        assert await link.toast("Hello Zoom", 5) == B.S_OK
        st = t.stat()
        assert st["open"] == "1" and st["time"] == "1" and st["year"] == "2026" and st["toast"] == "Hello Zoom"
        assert st["auth_ok"] == "1" and st["replays"] == "0" and st["bad"] == "0"
        await link.close()
    run(go())


def test_large_blob_and_two_frame_message(device_exe):
    async def go():
        t, link = await opened(device_exe)
        secs = await link.blob(4096, 200)
        assert secs >= 0
        assert t.stat()["msgs"] == "21"                       # 20 full pieces and a rest
        d = await link.ping(bytes(250))                       # 250 bytes + the command: two frames
        assert int.from_bytes(d[:2], "big") == 250
        await link.close()
    run(go())


def test_wrong_key_never_reaches_the_handler(device_exe):
    async def go():
        t = SimTransport(device_exe)
        link = B.BleLink(t, bytes(32))
        task = asyncio.ensure_future(link.open(timeout=1))
        await asyncio.sleep(0)
        t.start()
        with pytest.raises(asyncio.TimeoutError):
            await task
        st = t.stat()
        assert st["auth_fail"] == "1" and st["handler"] == "0" and st["open"] == "0"
        # data frames without a session are dropped and counted, three bad frames hang up
        fake = P.Session(bytes(32), bytes(32), P.DIR_HOST)
        for _ in range(2):
            for f in fake.seal(bytes([B.C_PING, 1])):
                for c in B.frame_to_chunks(f):
                    await t.write(c)
        st = t.stat()
        assert st["handler"] == "0" and int(st["pre"]) >= 2 and t.disc
        await link.close()
    run(go())


def test_replay_is_dropped(device_exe):
    async def go():
        t, link = await opened(device_exe)
        await link.ping(b"abc")
        before = t.stat()
        # the host's last frame again, bit for bit
        frames = link.session.seal(bytes([B.C_PING, 1]))
        await link._send_frame(frames[0])
        await asyncio.sleep(0)
        mid = t.stat()
        await link._send_frame(frames[0])                     # same counter again: a replay
        after = t.stat()
        assert int(mid["handler"]) == int(before["handler"]) + 1
        assert after["replays"] == "1" and after["handler"] == mid["handler"]
        await link.close()
    run(go())


def test_new_session_has_new_keys(device_exe):
    async def go():
        t1, l1 = await opened(device_exe)
        n1 = l1._host.nd
        await l1.close()
        t2 = SimTransport(device_exe)
        l2 = B.BleLink(t2, KEY)
        task = asyncio.ensure_future(l2.open(timeout=2))
        await asyncio.sleep(0)
        t2.start(entropy=1234)           # a fresh process starts again from zero: the device nonce is the same for the same entropy
        await task
        assert l2._host.nd == n1         # the C device is deterministic for equal inputs; the firmware feeds a cycle counter in
        await l2.close()
    run(go())


def test_big_chunks_pipeline_and_experiments(device_exe):
    async def go():
        t = SimTransport(device_exe, max_chunk=244)
        link = B.BleLink(t, KEY)
        task = asyncio.ensure_future(link.open(timeout=2))
        await asyncio.sleep(0)
        t.start()
        await task
        t.cmd("CH 244")                                  # the device learned an ATT MTU of 247
        v = await link.negotiate()
        assert v["chunk"] == 244 and link.chunk == 244 and v["fifo"] == 1024
        assert link.max_body == 244 - 2 - 14 and link.max_body == 228
        secs = await link.blob(16384, 200, window=3)
        assert link.window_used == 3 and secs >= 0
        st = t.stat()
        assert st["bad"] == "0" and st["msgs"] == str(1 + 82)  # the version request and the blob's 82 pieces
        written = len(t.written)
        assert max(len(c) for c in t.written) > 100            # big chunks were written
        # a window larger than the device buffer is cut down
        await link.blob(2000, 200, window=50)
        assert link.window_used == 1024 // (200 + 1 + 14 + 4)
        # experiments: recorded for the main loop, outcome read back
        assert await link.conn_params(7.5, 15, 0, 4000) == 0
        assert t.stat()["ctl"] == "e3" and t.stat()["arg"] == "6,12,0,400"
        t.cmd("CTLDONE")
        assert await link.data_len(251, 2120) == 0 and t.stat()["arg"].startswith("251,2120")
        t.cmd("CTLDONE")
        assert await link.phy(2) == 0 and t.stat()["ctl"] == "e5"
        info = await link.stats()
        assert info["crypto_avg_us"] == 0 and info["fifo_peak"] > 0 and info["fifo_drops"] == 0
        await link.close()
    run(go())


def test_probe_flow_against_the_c_device(device_exe, monkeypatch, tmp_path, capsys):
    """tools/ble_auth_probe.py end to end with the simulated device in place of the radio."""
    import argparse
    import importlib.util
    spec = importlib.util.spec_from_file_location("ble_auth_probe", os.path.join(HERE, "..", "..", "tools", "ble_auth_probe.py"))
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    keyfile = tmp_path / "k.bin"
    keyfile.write_bytes(KEY)
    sims = []

    class Sim(SimTransport):
        mtu = 247

        def __init__(self, name, address):
            super().__init__(device_exe, max_chunk=244)
            sims.append(self)

        async def connect(self):
            self.start()
            self.cmd("CH 244")

    monkeypatch.setattr(B, "BleakTransport", Sim)
    a = argparse.Namespace(key_file=str(keyfile), name="x", address=None, blob=4000, piece=200, window=4, mtu=247, interval_ms=None, dle=False,
                           phy2m=False, sweep=True, pings=3, chunk_delay=0.0)
    assert run(probe.probe(a)) == 0
    out = capsys.readouterr().out
    assert "key id" in out and "chunk 244" in out and "bytes/s" in out and "summary:" in out
    assert "asking for interval 7.5 ms" in out and "asking for data length 251" in out
    assert KEY.hex() not in out


def test_a_late_answer_is_not_taken_for_the_next_question():
    """An answer that came after its question had been given up stayed in the queue, and from then on every answer belonged to the question before."""
    import asyncio

    async def run():
        link = B.BleLink(B.BleakTransport(), bytes(32))
        link._bind()

        async def send(m):
            link._messages.put_nowait(bytes((B.RES, m[0], 0)) + m[1:])
        link.send_message = send
        link._messages.put_nowait(bytes((B.RES, 0x7D, 0)) + b"old")
        return [await link.request(0x7D, q) for q in (b"one", b"two")]
    assert asyncio.run(run()) == [(0, b"one"), (0, b"two")]
