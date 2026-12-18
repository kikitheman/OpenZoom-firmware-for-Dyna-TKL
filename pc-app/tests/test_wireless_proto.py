"""Wireless link frames (wireless_proto.py) and their C twin (firmware/screen/app/wireless_auth.h).
Designed and tested on the PC only: no radio is involved anywhere (docs/screen-bluetooth.md)."""
import hashlib
import hmac as stdhmac
import os
import subprocess

import pytest

from openzoom_app import wireless_proto as W
from openzoom_app.weather import screen_frame

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = bytes(range(32))
ND = bytes.fromhex("0102030405060708")
NH = bytes.fromhex("a1a2a3a4a5a6a7a8")


def opened_pair(key=KEY, nd=ND, nh=NH):
    host, dev = W.Host(key, nh), W.Device(key, nd)
    sess = host.on_opened(dev.on_open(host.on_hello(dev.hello())))
    return sess, dev


# ---------------------------------------------------------------- primitives

def test_hmac_matches_rfc4231():
    cases = [
        (b"\x0b" * 20, b"Hi There", "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"),
        (b"Jefe", b"what do ya want for nothing?", "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"),
        (b"\xaa" * 131, b"Test Using Larger Than Block-Size Key - Hash Key First",
         "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"),
    ]
    for key, data, want in cases:
        assert stdhmac.new(key, data, hashlib.sha256).hexdigest() == want
        assert W._hmac(key, data).hex() == want


def test_keys_are_separated():
    k_mac, k_enc = W.session_keys(KEY, ND, NH)
    assert k_mac != k_enc and len(k_mac) == len(k_enc) == 32
    assert W.session_keys(KEY, ND, bytes(8))[0] != k_mac            # a new host nonce makes new keys
    assert W.session_keys(KEY, bytes(8), NH)[0] != k_mac            # a new device nonce too
    assert W.open_tag(KEY, ND, NH) != W.opened_tag(KEY, ND, NH)     # the two handshake tags cannot stand in for each other


def test_known_answer_frames():
    """Frozen bytes: a change here changes the wire format (and must change the C header and the docs too)."""
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    hello = dev.hello()
    assert hello.hex() == "01010102030405060708"
    open_f = host.on_hello(hello)
    assert open_f.hex() == "02a1a2a3a4a5a6a7a8" + W.open_tag(KEY, ND, NH).hex()
    sess = host.on_opened(dev.on_open(open_f))
    frames = sess.seal(bytes([0x72, 0x00, 0x04]) + b"HI")
    assert len(frames) == 1 and frames[0][:6].hex() == "100300000001"[:12] and len(frames[0]) == 6 + 5 + 8
    assert frames[0] == W.seal_fragment(*W.session_keys(KEY, ND, NH), W.DIR_HOST, 1, 3, bytes([0x72, 0, 4]) + b"HI")


# ---------------------------------------------------------------- the link

def test_message_round_trip_both_ways():
    host, dev = opened_pair()
    msg = bytes([0x72, 0x00, 0x04]) + b"HELLO FROM THE PC"
    (frame,) = host.seal(msg)
    assert msg not in frame and b"HELLO" not in frame               # the text is not on the air in the clear
    assert dev.on_data(frame) == msg
    answer = bytes([0x72, 0x00, 0xFE, 0x00])
    (reply,) = dev.session.seal(answer)
    assert host.receive(reply) == answer


def test_long_messages_are_split_and_rebuilt():
    host, dev = opened_pair()
    msg = bytes([0x7A]) + os.urandom(W.MAX_MESSAGE - 1)
    frames = host.seal(msg)
    assert len(frames) == 3 and all(len(f) <= W.MAX_FRAME for f in frames)
    assert [dev.on_data(f) for f in frames] == [None, None, msg]
    assert host.tx_ctr == 3


def test_bad_tag_is_refused_and_counted():
    host, dev = opened_pair()
    (frame,) = host.seal(b"\x38" + bytes(10))
    for i in range(len(frame)):                                     # a flipped bit anywhere is caught
        bad = bytearray(frame)
        bad[i] ^= 0x01
        d2 = opened_pair()[1]
        with pytest.raises(W.WirelessError):
            d2.on_data(bytes(bad))
    assert dev.on_data(frame) == b"\x38" + bytes(10)


def test_replay_and_reorder_are_refused():
    host, dev = opened_pair()
    (a,), (b,) = host.seal(b"\x38" + b"a" * 9), host.seal(b"\x38" + b"b" * 9)
    assert dev.on_data(b) == b"\x38" + b"b" * 9
    with pytest.raises(W.Replay):                                   # the older frame arrives late
        dev.on_data(a)
    with pytest.raises(W.Replay):                                   # the same frame again
        dev.on_data(b)
    assert dev.bad == 0                                             # a replay is not a forgery attempt


def test_frames_from_another_session_do_not_work():
    host1, dev1 = opened_pair(nd=ND)
    host2, dev2 = opened_pair(nd=bytes(8))                          # same key, other device nonce
    (frame,) = host1.seal(b"\x38" + bytes(9))
    with pytest.raises(W.BadTag):
        dev2.on_data(frame)
    other_key = opened_pair(key=bytes(32))[1]
    with pytest.raises(W.BadTag):
        other_key.on_data(frame)


def test_direction_cannot_be_reflected():
    host, dev = opened_pair()
    (frame,) = host.seal(b"\x38" + bytes(9))
    with pytest.raises(W.BadTag):
        host.receive(frame)                                         # the PC's own frame sent back to it


def test_wrong_key_cannot_open():
    host, dev = W.Host(bytes(32), NH), W.Device(KEY, ND)
    with pytest.raises(W.BadTag):
        dev.on_open(host.on_hello(dev.hello()))
    assert dev.session is None and dev.bad == 1


def test_device_must_prove_the_key_too():
    host = W.Host(KEY, NH)
    host.on_hello(W.Device(KEY, ND).hello())
    with pytest.raises(W.BadTag):
        host.on_opened(bytes([W.T_OPENED]) + bytes(8))


def test_open_replayed_on_a_new_connection_fails():
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    open_f = host.on_hello(dev.hello())
    dev2 = W.Device(KEY, bytes.fromhex("1112131415161718"))         # next connection: new device nonce
    with pytest.raises(W.BadTag):
        dev2.on_open(open_f)


def test_data_before_open_and_second_open_are_refused():
    dev = W.Device(KEY, ND)
    with pytest.raises(W.BadState):
        dev.on_data(bytes(20))
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    open_f = host.on_hello(dev.hello())
    dev.on_open(open_f)
    with pytest.raises(W.BadState):
        dev.on_open(open_f)


def test_fragment_rules():
    host, dev = opened_pair()
    msg = bytes([0x7A]) + os.urandom(500)
    f1, f2, f3 = host.seal(msg)
    with pytest.raises(W.BadFragment):                              # a middle piece without its start
        dev.on_data(f2)
    h2, d2 = opened_pair()
    g1, g2, g3 = h2.seal(msg)
    d2.on_data(g1)
    with pytest.raises(W.BadFragment):                              # a piece missing in the middle
        d2.on_data(g3)
    h3, d3 = opened_pair()
    big = h3.seal(bytes([0x7A]) + os.urandom(W.MAX_MESSAGE - 1))
    d3.on_data(big[0])
    d3.on_data(big[1])
    extra = W.seal_fragment(*W.session_keys(KEY, ND, NH), W.DIR_HOST, 3, 0, bytes(100))
    with pytest.raises(W.TooBig):
        d3.on_data(extra)


def test_length_and_type_checks():
    host, dev = opened_pair()
    for bad in (b"", bytes(5), bytes(W.MAX_FRAME + 1), b"\x11" + bytes(20)):
        with pytest.raises(W.WirelessError):
            dev.on_data(bad)
    assert dev.bad == 4


def test_command_allowlist():
    yes = [b"\x38" + bytes(9), b"\x72\x00\x04hi", b"\x61\x00" + bytes(8), b"\x60\x00" + bytes(8), b"\x63\x00\x01", b"\x77\x00\xff",
           b"\x79\x00\x00\x00", b"\x7a\x00", b"\x7c\x00", b"\x7d\x00", b"\xfb\x00", b"\x78\x00\xf9", b"\x78\x00\xff", b"\x78\x00\x07", b"\x70\x00"]
    no = [b"", b"\x64\x00\x02\x00", b"\x35" + bytes(20), b"\x32\x00\x02", b"\x78\x00\xfc", b"\x78\x00\xf7", b"\x78\x00\xf6",
          b"\x78\x00\xfb", b"\x78\x00\xfd", b"\x78\x00", b"\x00\x00", b"\xa5\x00", b"\x01", b"\x3a\x00", b"\x7e\x00", b"\x80\x00"]
    assert all(W.command_allowed(m) for m in yes)
    assert not any(W.command_allowed(m) for m in no)


def test_a5_helpers_match_the_pc_app():
    for cmd, payload in ((0x72, b"\x00\x04hi"), (0x38, bytes(10)), (0xFB, b"\x00")):
        frame = screen_frame(cmd, payload)
        assert W.join_a5(cmd, payload) == frame
        assert W.split_a5(frame) == (cmd, payload)
    with pytest.raises(ValueError):
        W.split_a5(screen_frame(0x72, b"x")[:-1] + b"\x00")
    with pytest.raises(ValueError):
        W.split_a5(b"\x00\x01\x00\x00\x00")


def test_upload_chunk_fits_one_write_and_is_8_aligned():
    n = W.upload_chunk_size()
    assert n == 224 and n % 8 == 0
    message = bytes([0x61, 0x00]) + bytes(4) + bytes(n)               # the upload write: cmd, 00, offset(4), data
    assert len(message) <= W.MAX_BODY
    host, dev = opened_pair()
    assert len(host.seal(message)) == 1 and max(len(f) for f in host.seal(message)) <= W.MAX_FRAME


def test_a_theme_in_chunks():
    """100 KB goes out as a few hundred writes; every one is accepted, in order, and the data comes out whole."""
    host, dev = opened_pair()
    theme = os.urandom(100 * 1024)
    n, got = W.upload_chunk_size(), bytearray(len(theme))
    writes = 0
    for off in range(0, len(theme), n):
        message = b"\x61\x00" + off.to_bytes(4, "little") + theme[off:off + n]
        for f in host.seal(message):
            msg = dev.on_data(f)
            writes += 1
        assert msg[:2] == b"\x61\x00"
        o = int.from_bytes(msg[2:6], "little")
        got[o:o + len(msg) - 6] = msg[6:]
    assert bytes(got) == theme and writes == -(-len(theme) // n)


# ---------------------------------------------------------------- the C twin

def _gcc():
    import shutil
    for c in (shutil.which("gcc"), r"C:\QMK_MSYS\mingw64\bin\gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


@pytest.fixture(scope="module")
def c_exe(tmp_path_factory):
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "ozw_host.c")
    exe = str(tmp_path_factory.mktemp("ozw") / "ozw_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    return exe, env


class CDevice:
    """The C code driven line by line."""

    def __init__(self, c_exe):
        exe, env = c_exe
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        assert self.p.stdout.readline().strip() == "RFC4231 OK"

    def ask(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        return self.p.stdout.readline().strip()

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)

    @staticmethod
    def h(b):
        return b.hex() if b else "-"


@pytest.fixture
def cdev(c_exe):
    d = CDevice(c_exe)
    yield d
    d.close()


def test_c_hmac_matches_python(cdev):
    for klen in (0, 1, 32, 63, 64, 65, 131):
        for dlen in (0, 1, 55, 56, 63, 64, 65, 119, 120, 200):
            key, data = os.urandom(klen), os.urandom(dlen)
            assert cdev.ask("hmac %s %s" % (cdev.h(key), cdev.h(data))) == stdhmac.new(key, data, hashlib.sha256).hexdigest()


def test_c_state_size_is_small(cdev):
    assert int(cdev.ask("size")) <= 128


def test_c_handshake_and_frames_match_python(cdev):
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    assert cdev.ask("hello " + ND.hex()) == dev.hello().hex()
    open_f = host.on_hello(dev.hello())
    rc, opened = cdev.ask("open %s %s" % (KEY.hex(), open_f.hex())).split()
    assert rc == "0" and bytes.fromhex(opened) == dev.on_open(open_f)
    sess = host.on_opened(bytes.fromhex(opened))
    # PC -> C: every kind of message, including fragmented ones, is accepted and decrypted identically
    for size in (1, 9, 100, 229, 230, 231, 400, 512):
        msg = bytes([0x7A]) + os.urandom(size - 1)
        frames = sess.seal(msg)
        for f in frames[:-1]:
            assert cdev.ask("rx " + f.hex()).split()[0] == "1"
        rc, got = cdev.ask("rx " + frames[-1].hex()).split()
        assert rc == "2" and bytes.fromhex(got) == msg
    # C -> PC: frames the C code seals open in Python; and the C code makes the same bytes as Python
    ctr = 0
    for body in (b"\x72\x00\xfe\x00", os.urandom(230)):
        new_ctr, frame = cdev.ask("seal %x %d 3 %s" % (W.DIR_DEVICE, ctr, body.hex())).split()
        ctr = int(new_ctr)
        py = W.seal_fragment(sess.k_mac, sess.k_enc, W.DIR_DEVICE, ctr, 3, body)
        assert bytes.fromhex(frame) == py and sess.receive(py) == body


def test_c_refusals_match_python(cdev):
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    cdev.ask("hello " + ND.hex())
    open_f = host.on_hello(dev.hello())
    assert cdev.ask("open %s %s" % (KEY.hex(), open_f.hex())).split()[0] == "0"
    dev.on_open(open_f)
    sess = host.on_opened(W.Device(KEY, ND).on_open(open_f))
    (a,), (b,) = sess.seal(b"\x38" + b"a" * 9), sess.seal(b"\x38" + b"b" * 9)
    codes = {W.BadLength: -1, W.BadType: -2, W.BadState: -3, W.BadTag: -4, W.Replay: -5, W.BadFragment: -6, W.TooBig: -7}
    flipped = bytearray(b)
    flipped[8] ^= 1
    cases = [bytes(5), b"\x11" + b[1:], bytes(flipped), b, a, b, b + b"\x00"]
    for f in cases:
        try:
            py = dev.on_data(f)
            want = "2" if py is not None else "1"
        except W.WirelessError as e:
            want = str(codes[type(e)])
        got = cdev.ask("rx " + f.hex()).split()[0]
        assert got == want, (f.hex(), got, want)
    assert int(cdev.ask("bad")) == dev.bad == 4                     # length, type and tag failures count (4: the last case has an extra byte); replays do not


def test_c_refuses_wrong_open_and_data_before_open(cdev):
    host, dev = W.Host(KEY, NH), W.Device(KEY, ND)
    cdev.ask("hello " + ND.hex())
    assert cdev.ask("rx " + "10010000000112345678abcdef0123456789").split()[0] == "-3"
    open_f = host.on_hello(dev.hello())
    assert cdev.ask("open %s %s" % (bytes(32).hex(), open_f.hex())).split()[0] == "-4"        # the wrong key
    assert cdev.ask("open %s %s" % (KEY.hex(), open_f[:-1].hex())).split()[0] == "-1"
    assert cdev.ask("open %s %s" % (KEY.hex(), (b"\x03" + open_f[1:]).hex())).split()[0] == "-2"
    assert cdev.ask("open %s %s" % (KEY.hex(), open_f.hex())).split()[0] == "0"
    assert cdev.ask("open %s %s" % (KEY.hex(), open_f.hex())).split()[0] == "-3"              # a second OPEN


def test_c_allowlist_matches_python(cdev):
    for cmd in range(256):
        for sub in (0x00, 0x01, 0x07, 0x08, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xFF):
            msg = bytes([cmd, 0, sub]) + bytes(3)
            assert cdev.ask("allowed " + msg.hex()) == str(int(W.command_allowed(msg))), msg.hex()
